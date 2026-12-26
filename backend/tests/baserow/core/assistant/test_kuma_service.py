import json
from unittest.mock import patch

from django.urls import reverse

import pytest
import requests

from baserow.core.assistant.service import KumaService
from baserow.core.models import AssistantChat, AssistantChatMessage


class FakeStreamResponse:
    def __init__(self, lines, status_code=200):
        self.lines = lines
        self.status_code = status_code
        self.closed = False

    @property
    def text(self):
        return "\n".join(self.lines)

    def iter_lines(self, decode_unicode=False):
        return iter(self.lines)

    def close(self):
        self.closed = True


class FakeResponse:
    def __init__(self, payload=None, status_code=200, text=""):
        self.payload = payload or {}
        self.status_code = status_code
        self.text = text or json.dumps(self.payload)

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}")


def _stream_lines(tokens=(), tool_calls=None):
    lines = []
    for token in tokens:
        lines.append(
            json.dumps(
                {"message": {"role": "assistant", "content": token}, "done": False}
            )
        )
    if tool_calls:
        lines.append(
            json.dumps(
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": tool_calls,
                    },
                    "done": False,
                }
            )
        )
    lines.append(
        json.dumps({"message": {"role": "assistant", "content": ""}, "done": True})
    )
    return lines


def _parse_sse(response):
    raw = b"".join(response.streaming_content).decode("utf-8")
    events = []
    for block in raw.replace("\r\n", "\n").split("\n\n"):
        block = block.strip()
        if block.startswith("data: "):
            events.append(json.loads(block[len("data: ") :]))
    return events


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
    assert data[0]["model"] == ""


@pytest.mark.django_db
def test_list_assistant_models(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    url = reverse("api:assistant:models")

    with patch(
        "baserow.core.assistant.service.requests.get",
        return_value=FakeResponse(
            {
                "models": [
                    {"name": "llama3:8b"},
                    {"name": "qwen3:1.7b"},
                    {
                        "name": "nomic-embed-text:latest",
                        "capabilities": ["embedding"],
                    },
                    {"name": "mxbai-embed-large"},
                ]
            }
        ),
    ) as get:
        response = api_client.get(
            f"{url}?workspace_id={workspace.id}",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )

    assert response.status_code == 200, response.content
    assert response.json() == {
        "models": ["qwen3:1.7b", "llama3:8b"],
        "default_model": "qwen3:1.7b",
    }
    get.assert_called_once_with("http://ollama.test/api/tags", timeout=10)


@pytest.mark.django_db
def test_send_message_streams_tokens_generates_title_and_uses_workspace_context(
    api_client, data_fixture
):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    user.profile.language = "fr"
    user.profile.save()
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    data_fixture.build_table(
        user=user,
        database=database,
        name="Tasks",
        columns=[("Name", "text")],
        rows=[["Alice"]],
    )

    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})

    stream_response = FakeStreamResponse(_stream_lines(tokens=["Hello ", "world"]))
    title_response = FakeResponse({"message": {"content": '"Table Help"'}})
    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=[stream_response, title_response],
    ) as post:
        response = api_client.post(
            url,
            {"message": "How do I create a table?", "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
            HTTP_ACCEPT="text/event-stream",
        )
        events = _parse_sse(response)

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/event-stream")
    assert [e for e in events if e["type"] == "token"] == [
        {"type": "token", "content": "Hello "},
        {"type": "token", "content": "world"},
    ]
    done = [e for e in events if e["type"] == "done"][0]
    assert done["chat"]["title"] == "Table Help"
    assert done["chat"]["model"] == "qwen3:1.7b"
    assert [m["role"] for m in done["messages"]] == ["human", "ai"]
    assert done["messages"][1]["content"] == "Hello world"
    assert done["messages"][0]["content"] == "How do I create a table?"

    assert post.call_count == 2
    chat_call = post.call_args_list[0]
    assert chat_call[0][0] == "http://ollama.test/api/chat"
    payload = chat_call[1]["json"]
    assert payload["model"] == "qwen3:1.7b"
    assert payload["stream"] is True
    assert payload["think"] is False
    tool_names = {tool["function"]["name"] for tool in payload["tools"]}
    assert tool_names == {
        "list_databases",
        "list_tables",
        "list_fields",
        "list_views",
        "list_rows",
        "semantic_search_rows",
        "remember_fact",
        "search_documents",
        "create_rows",
        "update_rows",
        "create_fields",
        "create_view",
        "create_dashboard",
        "create_database_schema",
    }
    system_prompt = payload["messages"][0]["content"]
    assert "French" in system_prompt
    assert "Tasks" in system_prompt
    assert "Alice" not in system_prompt
    assert payload["messages"][-1] == {
        "role": "user",
        "content": "How do I create a table?",
    }

    title_call = post.call_args_list[1]
    assert title_call[1]["json"]["stream"] is False
    assert title_call[1]["json"]["model"] == "qwen3:1.7b"

    assert AssistantChatMessage.objects.count() == 2
    chat.refresh_from_db()
    assert chat.title == "Table Help"
    assert chat.model == "qwen3:1.7b"


@pytest.mark.django_db
def test_send_message_stream_executes_read_only_tools(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, fields, rows = data_fixture.build_table(
        user=user,
        database=database,
        columns=[("Name", "text")],
        rows=[["Alice"]],
    )
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})

    tool_calls = [
        {"function": {"name": "list_rows", "arguments": {"table_id": table.id}}}
    ]
    first_stream = FakeStreamResponse(_stream_lines(tool_calls=tool_calls))
    second_stream = FakeStreamResponse(_stream_lines(tokens=["There is 1 row."]))
    title_response = FakeResponse({"message": {"content": "Count rows"}})
    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=[first_stream, second_stream, title_response],
    ) as post:
        response = api_client.post(
            url,
            {"message": "How many rows are in the table?", "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)

    assert response.status_code == 200
    tool_events = [e for e in events if e["type"] == "tool"]
    assert [(e["status"], e["name"]) for e in tool_events] == [
        ("start", "list_rows"),
        ("done", "list_rows"),
    ]
    tokens = [e["content"] for e in events if e["type"] == "token"]
    assert "".join(tokens) == "There is 1 row."
    done = [e for e in events if e["type"] == "done"][0]
    assert done["messages"][1]["content"] == "There is 1 row."

    assert post.call_count == 3
    second_payload = post.call_args_list[1][1]["json"]
    tool_messages = [
        message for message in second_payload["messages"] if message["role"] == "tool"
    ]
    assert len(tool_messages) == 1
    assert tool_messages[0]["tool_name"] == "list_rows"
    assert "Alice" in tool_messages[0]["content"]


@pytest.mark.django_db
def test_execute_tool_respects_workspace_and_permissions(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    other_workspace = data_fixture.create_workspace(user=user)
    other_database = data_fixture.create_database_application(
        user=user, workspace=other_workspace
    )
    other_table, _, _ = data_fixture.build_table(
        user=user,
        database=other_database,
        columns=[("Name", "text")],
        rows=[],
    )

    service = KumaService()
    assert service.execute_tool(user, workspace, "list_tables", {}) == []
    result = service.execute_tool(user, other_workspace, "list_tables", {})
    assert result == [
        {
            "id": other_table.id,
            "name": other_table.name,
            "database_id": other_table.database_id,
        }
    ]
    assert "error" in service.execute_tool(user, workspace, "list_rows", {})


@pytest.mark.django_db
def test_send_message_handles_unavailable_ollama(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})

    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=requests.RequestException("down"),
    ):
        response = api_client.post(
            url,
            {"message": "Hello", "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)

    assert response.status_code == 200
    error_events = [e for e in events if e["type"] == "error"]
    assert error_events == [{"type": "error", "code": "ERROR_ASSISTANT_UNAVAILABLE"}]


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


@pytest.mark.django_db
def test_write_proposal_confirm_and_undo(api_client, data_fixture):
    from baserow.contrib.database.mcp import services as mcp
    from baserow.core.models import AssistantToolCall

    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, fields, _ = data_fixture.build_table(
        user=user,
        database=database,
        columns=[("Name", "text")],
        rows=[],
    )
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})
    tool_calls = [
        {
            "function": {
                "name": "create_rows",
                "arguments": {
                    "table_id": table.id,
                    "rows": [{"Name": "Created by Kuma"}],
                },
            }
        }
    ]
    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=[
            FakeStreamResponse(_stream_lines(tool_calls=tool_calls)),
            FakeStreamResponse(_stream_lines(tokens=["Please confirm."])),
            FakeResponse({"message": {"content": "Create a row"}}),
        ],
    ):
        response = api_client.post(
            url,
            {"message": "Create a row", "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)

    actions = [event["action"] for event in events if event["type"] == "action"]
    assert len(actions) == 1
    action = actions[0]
    assert action["name"] == "create_rows"
    assert action["status"] == "pending"
    assert action["requires_confirmation"] is True
    assert mcp.list_rows(user, workspace, table.id)["count"] == 0

    done = [event for event in events if event["type"] == "done"][0]
    assert done["tool_calls"][0]["id"] == action["id"]

    # The journal is visible in the chat response.
    chat_response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert chat_response.status_code == 200
    assert chat_response.json()["tool_calls"][0]["name"] == "create_rows"

    confirm_url = reverse(
        "api:assistant:action",
        kwargs={
            "chat_uuid": chat.uuid,
            "tool_call_id": action["id"],
            "action": "confirm",
        },
    )
    response = api_client.post(confirm_url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "confirmed"
    rows = mcp.list_rows(user, workspace, table.id)
    assert rows["count"] == 1
    assert rows["results"][0]["Name"] == "Created by Kuma"

    undo_url = reverse(
        "api:assistant:action",
        kwargs={
            "chat_uuid": chat.uuid,
            "tool_call_id": action["id"],
            "action": "undo",
        },
    )
    response = api_client.post(undo_url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "undone"
    assert mcp.list_rows(user, workspace, table.id)["count"] == 0
    assert AssistantToolCall.objects.get(id=action["id"]).status == "undone"


@pytest.mark.django_db
def test_update_proposal_confirm_reject_and_undo(api_client, data_fixture):
    from baserow.contrib.database.mcp import services as mcp

    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, fields, _ = data_fixture.build_table(
        user=user,
        database=database,
        columns=[("Name", "text")],
        rows=[],
    )
    row = mcp.create_rows(user, workspace, table.id, [{"Name": "Original"}])[0]
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})

    def _propose(name):
        return [
            FakeStreamResponse(
                _stream_lines(
                    tool_calls=[
                        {
                            "function": {
                                "name": "update_rows",
                                "arguments": {
                                    "table_id": table.id,
                                    "rows": [{"id": row["id"], "Name": name}],
                                },
                            }
                        }
                    ]
                )
            ),
            FakeStreamResponse(_stream_lines(tokens=["Please confirm."])),
        ]

    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=[
            *_propose("Updated"),
            FakeResponse({"message": {"content": "Update row"}}),
        ],
    ):
        response = api_client.post(
            url,
            {"message": "Update row", "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)
    action = [event["action"] for event in events if event["type"] == "action"][0]

    # Rejected action does not modify the row.
    reject_url = reverse(
        "api:assistant:action",
        kwargs={
            "chat_uuid": chat.uuid,
            "tool_call_id": action["id"],
            "action": "reject",
        },
    )
    response = api_client.post(reject_url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert mcp.get_row(user, workspace, table.id, row["id"])["Name"] == "Original"

    # A second proposal is confirmed then undone.
    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=[
            *_propose("Updated"),
            FakeResponse({"message": {"content": "Update row"}}),
        ],
    ):
        response = api_client.post(
            url,
            {"message": "Update row again", "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)
    action2 = [event["action"] for event in events if event["type"] == "action"][0]
    confirm_url = reverse(
        "api:assistant:action",
        kwargs={
            "chat_uuid": chat.uuid,
            "tool_call_id": action2["id"],
            "action": "confirm",
        },
    )
    response = api_client.post(confirm_url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 200
    assert mcp.get_row(user, workspace, table.id, row["id"])["Name"] == "Updated"
    undo_url = reverse(
        "api:assistant:action",
        kwargs={
            "chat_uuid": chat.uuid,
            "tool_call_id": action2["id"],
            "action": "undo",
        },
    )
    response = api_client.post(undo_url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 200
    assert mcp.get_row(user, workspace, table.id, row["id"])["Name"] == "Original"


@pytest.mark.django_db
def test_semantic_search_index_and_tool(data_fixture):
    from baserow.contrib.database.mcp import services as mcp

    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, _, _ = data_fixture.build_table(
        user=user,
        database=database,
        columns=[("Name", "text"), ("Description", "text")],
        rows=[["Alice", "Project manager in Paris"]],
    )
    service = KumaService()
    vector = [0.25] * 768
    with patch.object(
        KumaService,
        "_embed_texts",
        side_effect=lambda workspace, texts: [vector for _ in texts],
    ):
        indexed = service.ensure_workspace_index(user, workspace, force=True)
        assert indexed == 1
        results = service.semantic_search_rows(
            user, workspace, "Who manages projects in Paris?", limit=5
        )
    assert len(results) == 1
    result = results[0]
    assert result["table_id"] == table.id
    assert (
        result["row_id"] == mcp.list_rows(user, workspace, table.id)["results"][0]["id"]
    )
    assert "Alice" in result["content"]
    assert "Project manager in Paris" in result["content"]
    assert result["score"] == pytest.approx(1.0, abs=0.001)


@pytest.mark.django_db
def test_regenerate_feedback_and_cancel(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace, title="Existing title")
    human = AssistantChatMessage.objects.create(
        chat=chat, role=AssistantChatMessage.Role.HUMAN, content="Hello"
    )
    old_ai = AssistantChatMessage.objects.create(
        chat=chat, role=AssistantChatMessage.Role.AI, content="Old answer"
    )
    url = reverse("api:assistant:regenerate", kwargs={"chat_uuid": chat.uuid})
    with patch(
        "baserow.core.assistant.service.requests.post",
        return_value=FakeStreamResponse(_stream_lines(tokens=["New answer"])),
    ):
        response = api_client.post(
            url,
            {"model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)
    done = [event for event in events if event["type"] == "done"][0]
    assert done["operation"] == "regenerate"
    assert len(done["messages"]) == 1
    assert done["messages"][0]["content"] == "New answer"
    assert not AssistantChatMessage.objects.filter(id=old_ai.id).exists()
    assert list(
        AssistantChatMessage.objects.filter(chat=chat).values_list("content", flat=True)
    ) == ["Hello", "New answer"]

    new_ai_id = done["messages"][0]["id"]
    feedback_url = reverse(
        "api:assistant:feedback",
        kwargs={"chat_uuid": chat.uuid, "message_id": new_ai_id},
    )
    response = api_client.post(
        feedback_url,
        {"feedback": "up"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    assert response.json()["feedback"] == "up"

    cancel_url = reverse("api:assistant:cancel", kwargs={"chat_uuid": chat.uuid})
    response = api_client.post(cancel_url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 204
    chat.refresh_from_db()
    assert KumaService().should_cancel(chat) is True
    KumaService().clear_cancel(chat)
    assert KumaService().should_cancel(chat) is False


@pytest.mark.django_db
def test_cloud_provider_models_and_test_model_dispatch(api_client, data_fixture):
    from pydantic_ai.models.test import TestModel

    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    workspace.generative_ai_models_settings = {
        "openai": {"api_key": "sk-test", "models": ["gpt-4o-mini"]}
    }
    workspace.save()

    with patch(
        "baserow.core.assistant.service.requests.get",
        side_effect=requests.RequestException("ollama down"),
    ):
        response = api_client.get(
            reverse("api:assistant:models") + f"?workspace_id={workspace.id}",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
    assert response.status_code == 200, response.content
    assert "openai:gpt-4o-mini" in response.json()["models"]

    class FakeModelType:
        def is_enabled(self, workspace):
            return True

        def get_ai_model(self, model_name, workspace):
            return TestModel(call_tools=[], custom_output_text="Cloud answer")

    chat = KumaService().create_chat(user, workspace)
    service = KumaService()
    history = [{"role": "user", "content": "Hello"}]
    with patch.object(KumaService, "get_model_type", return_value=FakeModelType()):
        events = list(
            service.stream_answer(
                user,
                workspace,
                history,
                "openai:gpt-4o-mini",
                "You are a test assistant.",
                chat=chat,
            )
        )
    assert {"type": "token", "content": "Cloud answer"} in events
