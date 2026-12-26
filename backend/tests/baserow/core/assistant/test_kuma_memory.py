from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.urls import reverse

import pytest

from baserow.core.assistant.memory import KumaMemoryService
from baserow.core.assistant.service import KumaService, KumaUnavailableError
from baserow.core.models import (
    AssistantDocument,
    AssistantDocumentChunk,
    AssistantMemory,
)


def _vector_for_text(text):
    lower = (text or "").lower()
    if "banana" in lower or "yellow fruit" in lower:
        return [1.0] + [0.0] * 767
    if "rocket" in lower or "spacecraft" in lower:
        return [0.0, 1.0] + [0.0] * 766
    return [0.0, 0.0, 1.0] + [0.0] * 765


def _fake_embed_texts(workspace, texts):
    return [_vector_for_text(text) for text in texts]


@pytest.mark.django_db
def test_assistant_memory_crud_and_permissions(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    other_user, other_token = data_fixture.create_user_and_token()
    other_workspace = data_fixture.create_workspace(user=other_user)
    list_url = reverse("api:assistant:memory_list")
    auth = f"JWT {token}"

    response = api_client.post(
        list_url,
        {"workspace_id": workspace.id, "content": "The team uses Python."},
        format="json",
        HTTP_AUTHORIZATION=auth,
    )
    assert response.status_code == 200, response.content
    created = response.json()
    assert created["content"] == "The team uses Python."
    assert created["source"] == "manual"
    assert created["created_on"]
    assert AssistantMemory.objects.filter(
        id=created["id"], workspace=workspace, user=user, source="manual"
    ).exists()

    response = api_client.post(
        list_url,
        {"workspace_id": workspace.id, "content": "   "},
        format="json",
        HTTP_AUTHORIZATION=auth,
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_MEMORY_INVALID"

    other_memory = KumaMemoryService().add_memory(
        other_workspace, other_user, "Secret fact of the other workspace."
    )
    response = api_client.get(
        f"{list_url}?workspace_id={workspace.id}", HTTP_AUTHORIZATION=auth
    )
    assert response.status_code == 200
    data = response.json()
    assert [item["id"] for item in data] == [created["id"]]
    assert [item["content"] for item in data] == ["The team uses Python."]
    assert "Secret fact" not in response.content.decode()

    response = api_client.get(
        f"{list_url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {other_token}",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"

    response = api_client.post(
        list_url,
        {"workspace_id": workspace.id, "content": "Intruder fact"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {other_token}",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"
    assert not AssistantMemory.objects.filter(content="Intruder fact").exists()

    delete_url = reverse(
        "api:assistant:memory_detail", kwargs={"memory_id": other_memory.id}
    )
    response = api_client.delete(delete_url, HTTP_AUTHORIZATION=auth)
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_ASSISTANT_MEMORY_DOES_NOT_EXIST"
    assert AssistantMemory.objects.filter(id=other_memory.id).exists()

    response = api_client.delete(
        reverse("api:assistant:memory_detail", kwargs={"memory_id": 999999}),
        HTTP_AUTHORIZATION=auth,
    )
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_ASSISTANT_MEMORY_DOES_NOT_EXIST"

    delete_url = reverse(
        "api:assistant:memory_detail", kwargs={"memory_id": created["id"]}
    )
    response = api_client.delete(delete_url, HTTP_AUTHORIZATION=auth)
    assert response.status_code == 204
    assert not AssistantMemory.objects.filter(id=created["id"]).exists()


@pytest.mark.django_db
def test_workspace_memory_prompt_and_remember_fact_tool(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    other_workspace = data_fixture.create_workspace(user=user)
    memory_service = KumaMemoryService()
    memory_service.add_memory(workspace, user, "The main client is Acme Corp.")
    memory_service.add_memory(other_workspace, user, "Other workspace secret.")
    service = KumaService()

    prompt = service.get_system_prompt(user, workspace)
    assert "Workspace memory" in prompt
    assert "The main client is Acme Corp." in prompt
    assert "Other workspace secret." not in prompt
    assert "remember_fact" in prompt
    assert "search_documents" in prompt

    result = service.execute_tool(
        user,
        workspace,
        "remember_fact",
        {"content": "Our fiscal year starts in April."},
    )
    assert result["saved"] is True
    memory = AssistantMemory.objects.get(id=result["id"])
    assert memory.workspace_id == workspace.id
    assert memory.user_id == user.id
    assert memory.content == "Our fiscal year starts in April."
    assert memory.source == "chat"

    prompt = service.get_system_prompt(user, workspace)
    assert "Our fiscal year starts in April." in prompt

    error = service.execute_tool(user, workspace, "remember_fact", {"content": "  "})
    assert "error" in error
    assert AssistantMemory.objects.filter(workspace=workspace).count() == 2


@pytest.mark.django_db
def test_upload_document_chunks_embedding_and_list(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    auth = f"JWT {token}"
    list_url = reverse("api:assistant:documents_list")

    content = ("Banana is a yellow fruit. " * 80) + (
        "Rocket launches into space. " * 80
    )
    upload = SimpleUploadedFile(
        "notes.txt", content.encode("utf-8"), content_type="text/plain"
    )
    with patch.object(KumaService, "_embed_texts", side_effect=_fake_embed_texts):
        response = api_client.post(
            list_url,
            {"workspace_id": workspace.id, "file": upload},
            format="multipart",
            HTTP_AUTHORIZATION=auth,
        )
    assert response.status_code == 200, response.content
    data = response.json()
    assert data["name"] == "notes.txt"
    assert data["chunks_count"] >= 2
    assert data["created_on"]
    document = AssistantDocument.objects.get(id=data["id"])
    assert document.workspace_id == workspace.id
    assert document.user_id == user.id
    chunks = list(
        AssistantDocumentChunk.objects.filter(document=document).order_by(
            "chunk_index"
        )
    )
    assert len(chunks) == data["chunks_count"]
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    table = AssistantDocumentChunk._meta.db_table
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT COUNT(*), COUNT(embedding_vec) FROM {table} "  # noqa: S608
            "WHERE document_id = %s",
            [document.id],
        )
        total, indexed = cursor.fetchone()
    assert total == len(chunks)
    assert indexed == len(chunks)

    response = api_client.get(
        f"{list_url}?workspace_id={workspace.id}", HTTP_AUTHORIZATION=auth
    )
    assert response.status_code == 200
    listed = response.json()
    assert len(listed) == 1
    assert listed[0]["id"] == document.id
    assert listed[0]["name"] == "notes.txt"
    assert listed[0]["chunks_count"] == len(chunks)


@pytest.mark.django_db
def test_upload_document_validation_and_embedding_unavailable(
    api_client, data_fixture
):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    other_user, other_token = data_fixture.create_user_and_token()
    auth = f"JWT {token}"
    url = reverse("api:assistant:documents_list")

    def upload_file(name, raw, token_value=auth):
        return api_client.post(
            url,
            {
                "workspace_id": workspace.id,
                "file": SimpleUploadedFile(name, raw),
            },
            format="multipart",
            HTTP_AUTHORIZATION=token_value,
        )

    response = upload_file("empty.txt", b"")
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_DOCUMENT_INVALID"

    response = upload_file("blank.txt", b"   \n  ")
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_DOCUMENT_INVALID"

    response = upload_file("script.exe", b"binary content")
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_DOCUMENT_INVALID"

    response = upload_file("big.txt", b"a" * 310_000)
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_DOCUMENT_INVALID"

    response = upload_file("toolarge.txt", b"a" * 250_000)
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_DOCUMENT_INVALID"

    response = api_client.post(
        url,
        {"workspace_id": workspace.id},
        format="multipart",
        HTTP_AUTHORIZATION=auth,
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_DOCUMENT_INVALID"

    response = upload_file(
        "notes.txt", b"Hello", token_value=f"JWT {other_token}"
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"

    with patch.object(
        KumaService,
        "_embed_texts",
        side_effect=KumaUnavailableError("ollama down"),
    ):
        response = upload_file("notes.txt", b"Some valid text content.")
    assert response.status_code == 503
    assert response.json()["error"] == "ERROR_ASSISTANT_UNAVAILABLE"
    assert AssistantDocument.objects.count() == 0
    assert AssistantDocumentChunk.objects.count() == 0


@pytest.mark.django_db
def test_search_documents_tool_and_delete_document(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    other_workspace = data_fixture.create_workspace(user=user)
    empty_workspace = data_fixture.create_workspace(user=user)
    auth = f"JWT {token}"
    service = KumaService()
    memory_service = KumaMemoryService()

    with patch.object(KumaService, "_embed_texts", side_effect=_fake_embed_texts):
        document = memory_service.add_document(
            workspace, user, "fruits.txt", "Banana is a yellow fruit eaten in summer."
        )
        memory_service.add_document(
            workspace,
            user,
            "space.md",
            "Rocket launches send spacecraft into orbit.",
        )
        other_document = memory_service.add_document(
            other_workspace,
            user,
            "secret.txt",
            "Banana secret of another workspace.",
        )

        results = service.execute_tool(
            user,
            workspace,
            "search_documents",
            {"query": "Which yellow fruit?", "limit": 5},
        )
        assert isinstance(results, list)
        assert results, results
        first = results[0]
        assert first["document_id"] == document.id
        assert first["name"] == "fruits.txt"
        assert "Banana" in first["content"]
        assert first["chunk_index"] == 0
        assert first["score"] == pytest.approx(1.0, abs=0.001)
        assert all(result["document_id"] != other_document.id for result in results)

        limited = service.execute_tool(
            user,
            workspace,
            "search_documents",
            {"query": "rocket spacecraft", "limit": 1},
        )
        assert len(limited) == 1
        assert limited[0]["name"] == "space.md"
        assert limited[0]["score"] == pytest.approx(1.0, abs=0.001)

        error = service.execute_tool(
            user, workspace, "search_documents", {"query": "  "}
        )
        assert "error" in error
        assert memory_service.search_documents(empty_workspace, "anything") == []

    delete_url = reverse(
        "api:assistant:documents_detail", kwargs={"document_id": document.id}
    )
    response = api_client.delete(delete_url, HTTP_AUTHORIZATION=auth)
    assert response.status_code == 204
    assert not AssistantDocument.objects.filter(id=document.id).exists()
    assert not AssistantDocumentChunk.objects.filter(
        document_id=document.id
    ).exists()

    response = api_client.delete(delete_url, HTTP_AUTHORIZATION=auth)
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_ASSISTANT_DOCUMENT_DOES_NOT_EXIST"

    _, intruder_token = data_fixture.create_user_and_token()
    other_delete_url = reverse(
        "api:assistant:documents_detail", kwargs={"document_id": other_document.id}
    )
    response = api_client.delete(
        other_delete_url, HTTP_AUTHORIZATION=f"JWT {intruder_token}"
    )
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_ASSISTANT_DOCUMENT_DOES_NOT_EXIST"
    assert AssistantDocument.objects.filter(id=other_document.id).exists()
