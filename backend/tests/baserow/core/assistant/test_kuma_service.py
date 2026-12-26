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
            {"models": [{"name": "llama3:8b"}, {"name": "qwen3:1.7b"}]}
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
