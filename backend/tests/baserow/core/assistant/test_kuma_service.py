from unittest.mock import MagicMock, patch

from django.urls import reverse

import pytest

from baserow.core.assistant.service import KumaService
from baserow.core.models import AssistantChat, AssistantChatMessage


def _fake_ollama_response(content="Hello from Kuma"):
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"message": {"content": content}}
    return response


def _configure_workspace(workspace):
    workspace.generative_ai_models_settings = {
        "ollama": {"host": "http://ollama.test", "models": ["qwen3:1.7b"]}
    }
    workspace.save()


@pytest.mark.django_db
def test_create_and_list_assistant_chats(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    list_url = reverse("api:assistant:list")

    response = api_client.post(
        list_url,
        {"workspace_id": workspace.id},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    chat_uuid = response.json()["uuid"]
    assert AssistantChat.objects.filter(uuid=chat_uuid, user=user).exists()

    response = api_client.get(
        f"{list_url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["uuid"] == chat_uuid


@pytest.mark.django_db
def test_send_message_calls_ollama_and_saves_answer(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})

    with patch(
        "baserow.core.assistant.service.requests.post",
        return_value=_fake_ollama_response("Kuma answer"),
    ) as post:
        response = api_client.post(
            url,
            {"message": "How do I create a table?"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )

    assert response.status_code == 200, response.content
    data = response.json()
    messages = data["messages"]
    assert [m["role"] for m in messages] == ["human", "ai"]
    assert messages[0]["content"] == "How do I create a table?"
    assert messages[1]["content"] == "Kuma answer"
    assert data["chat"]["title"] == "How do I create a table?"

    post.assert_called_once()
    called_url = post.call_args[0][0]
    payload = post.call_args[1]["json"]
    assert called_url == "http://ollama.test/api/chat"
    assert payload["model"] == "qwen3:1.7b"
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][-1] == {
        "role": "user",
        "content": "How do I create a table?",
    }

    # The history is sent on the next call.
    with patch(
        "baserow.core.assistant.service.requests.post",
        return_value=_fake_ollama_response("Second answer"),
    ) as post:
        response = api_client.post(
            url,
            {"message": "And a field?"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
    assert response.status_code == 200
    sent_messages = post.call_args[1]["json"]["messages"]
    assert [m["role"] for m in sent_messages] == [
        "system",
        "user",
        "assistant",
        "user",
    ]


@pytest.mark.django_db
def test_send_message_handles_unavailable_ollama(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})

    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=__import__("requests").RequestException("down"),
    ):
        response = api_client.post(
            url,
            {"message": "Hello"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
    assert response.status_code == 503
    assert response.json()["error"] == "ERROR_ASSISTANT_UNAVAILABLE"


@pytest.mark.django_db
def test_send_empty_message_is_rejected(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})
    response = api_client.post(
        url,
        {"message": "   "},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_non_member_cannot_access_chats(api_client, data_fixture):
    owner = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=owner)
    other_user, other_token = data_fixture.create_user_and_token()
    list_url = reverse("api:assistant:list")

    response = api_client.get(
        f"{list_url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {other_token}",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"

    chat = KumaService().create_chat(owner, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})
    response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {other_token}")
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST"


@pytest.mark.django_db
def test_delete_assistant_chat(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})
    response = api_client.delete(url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 204
    assert not AssistantChat.objects.filter(uuid=chat.uuid).exists()
    assert AssistantChatMessage.objects.count() == 0
