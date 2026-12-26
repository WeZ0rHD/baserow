import json
from datetime import timedelta
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone

import pytest

from baserow.core.assistant.observability import record_usage
from baserow.core.assistant.service import KumaService
from baserow.core.models import (
    AssistantChatMessage,
    AssistantToolCall,
    AssistantUsage,
)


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
            import requests

            raise requests.HTTPError(f"status {self.status_code}")


def _stream_lines(tokens=(), done_usage=None):
    lines = []
    for token in tokens:
        lines.append(
            json.dumps(
                {"message": {"role": "assistant", "content": token}, "done": False}
            )
        )
    final = {"message": {"role": "assistant", "content": ""}, "done": True}
    if done_usage:
        final.update(done_usage)
    lines.append(json.dumps(final))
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
def test_send_message_records_answer_and_title_usage(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})

    stream_response = FakeStreamResponse(
        _stream_lines(
            tokens=["Hello ", "world"],
            done_usage={"prompt_eval_count": 120, "eval_count": 18},
        )
    )
    title_response = FakeResponse(
        {
            "message": {"content": "Table Help"},
            "prompt_eval_count": 40,
            "eval_count": 5,
        }
    )
    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=[stream_response, title_response],
    ):
        response = api_client.post(
            url,
            {"message": "How do I create a table?", "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)

    assert response.status_code == 200
    done = [event for event in events if event["type"] == "done"][0]
    assert done["usage"] == {
        "prompt_tokens": 120,
        "completion_tokens": 18,
        "total_tokens": 138,
    }

    rows = list(AssistantUsage.objects.filter(chat=chat).order_by("id"))
    assert len(rows) == 2
    answer_row = rows[0]
    assert answer_row.workspace_id == workspace.id
    assert answer_row.user_id == user.id
    assert answer_row.chat_id == chat.id
    assert answer_row.model == "qwen3:1.7b"
    assert answer_row.operation == "answer"
    assert answer_row.prompt_tokens == 120
    assert answer_row.completion_tokens == 18
    assert answer_row.total_tokens == 138

    title_row = rows[1]
    assert title_row.operation == "title"
    assert title_row.model == "qwen3:1.7b"
    assert title_row.prompt_tokens == 40
    assert title_row.completion_tokens == 5
    assert title_row.total_tokens == 45


@pytest.mark.django_db
def test_regenerate_records_usage_with_regenerate_operation(
    api_client, data_fixture
):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace, title="Existing title")
    AssistantChatMessage.objects.create(
        chat=chat, role=AssistantChatMessage.Role.HUMAN, content="Hello"
    )
    AssistantChatMessage.objects.create(
        chat=chat, role=AssistantChatMessage.Role.AI, content="Old answer"
    )
    url = reverse("api:assistant:regenerate", kwargs={"chat_uuid": chat.uuid})
    with patch(
        "baserow.core.assistant.service.requests.post",
        return_value=FakeStreamResponse(
            _stream_lines(
                tokens=["New answer"],
                done_usage={"prompt_eval_count": 50, "eval_count": 7},
            )
        ),
    ):
        response = api_client.post(
            url,
            {"model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)

    assert response.status_code == 200
    done = [event for event in events if event["type"] == "done"][0]
    assert done["usage"]["total_tokens"] == 57

    usage = AssistantUsage.objects.get(chat=chat)
    assert usage.operation == "regenerate"
    assert usage.model == "qwen3:1.7b"
    assert usage.prompt_tokens == 50
    assert usage.completion_tokens == 7
    assert usage.total_tokens == 57


@pytest.mark.django_db
def test_cloud_answer_records_cloud_usage(data_fixture):
    from pydantic_ai.models.test import TestModel

    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    workspace.generative_ai_models_settings = {
        "openai": {"api_key": "sk-test", "models": ["gpt-4o-mini"]}
    }
    workspace.save()

    class FakeModelType:
        def is_enabled(self, workspace):
            return True

        def get_ai_model(self, model_name, workspace):
            return TestModel(call_tools=[], custom_output_text="Cloud answer")

    chat = KumaService().create_chat(user, workspace)
    usage_out = {}
    with patch.object(KumaService, "get_model_type", return_value=FakeModelType()):
        events = list(
            KumaService().stream_answer(
                user,
                workspace,
                [{"role": "user", "content": "Hello"}],
                "openai:gpt-4o-mini",
                "You are a test assistant.",
                chat=chat,
                usage_out=usage_out,
            )
        )

    assert {"type": "token", "content": "Cloud answer"} in events
    usage = AssistantUsage.objects.get(chat=chat)
    assert usage.operation == "cloud"
    assert usage.workspace_id == workspace.id
    assert usage.user_id == user.id
    assert usage.model == "openai:gpt-4o-mini"
    assert usage.total_tokens == usage.prompt_tokens + usage.completion_tokens
    assert usage.total_tokens > 0
    assert usage_out["prompt_tokens"] == usage.prompt_tokens
    assert usage_out["completion_tokens"] == usage.completion_tokens


@pytest.mark.django_db
def test_usage_endpoint_totals_by_model_recent_and_permissions(
    api_client, data_fixture
):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    other_user, other_token = data_fixture.create_user_and_token()
    service = KumaService()
    chat1 = service.create_chat(user, workspace, title="Chat 1")
    chat2 = service.create_chat(user, workspace, title="Chat 2")

    answer_row = record_usage(workspace, user, chat1, "qwen3:1.7b", "answer", 10, 5)
    regenerate_row = record_usage(
        workspace, user, chat1, "qwen3:1.7b", "regenerate", 20, 5
    )
    cloud_row = record_usage(
        workspace, user, chat2, "openai:gpt-4o-mini", "cloud", 100, 50
    )
    other_workspace = data_fixture.create_workspace(user=other_user)
    record_usage(
        other_workspace, other_user, None, "qwen3:1.7b", "answer", 1000, 1000
    )

    url = reverse("api:assistant:usage")
    response = api_client.get(
        f"{url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    data = response.json()
    assert data["totals"] == {
        "requests": 3,
        "prompt_tokens": 130,
        "completion_tokens": 60,
        "total_tokens": 190,
    }
    assert data["by_model"] == [
        {
            "model": "openai:gpt-4o-mini",
            "requests": 1,
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150,
        },
        {
            "model": "qwen3:1.7b",
            "requests": 2,
            "prompt_tokens": 30,
            "completion_tokens": 10,
            "total_tokens": 40,
        },
    ]
    recent = data["recent"]
    assert len(recent) == 3
    assert [row["id"] for row in recent] == [
        cloud_row.id,
        regenerate_row.id,
        answer_row.id,
    ]
    assert recent[0]["chat_uuid"] == str(chat2.uuid)
    assert recent[0]["operation"] == "cloud"
    assert recent[1]["chat_uuid"] == str(chat1.uuid)
    assert recent[1]["operation"] == "regenerate"
    assert recent[2]["operation"] == "answer"
    assert set(recent[0].keys()) == {
        "id",
        "model",
        "operation",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "created_on",
        "chat_uuid",
    }

    # A non-member cannot read the usage of the workspace.
    response = api_client.get(
        f"{url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {other_token}",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"

    # An unknown workspace returns the existing workspace error (404).
    response = api_client.get(
        f"{url}?workspace_id=999999",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_GROUP_DOES_NOT_EXIST"

    # Another workspace only sees its own usage.
    response = api_client.get(
        f"{url}?workspace_id={other_workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {other_token}",
    )
    assert response.status_code == 200
    other_data = response.json()
    assert other_data["totals"]["requests"] == 1
    assert other_data["totals"]["total_tokens"] == 2000
    assert len(other_data["recent"]) == 1
    assert other_data["recent"][0]["chat_uuid"] is None


@pytest.mark.django_db
def test_usage_endpoint_recent_is_limited_to_twenty(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    base = timezone.now() - timedelta(hours=1)
    rows = []
    for index in range(25):
        row = record_usage(
            workspace, user, None, "qwen3:1.7b", "answer", index, 1
        )
        AssistantUsage.objects.filter(pk=row.pk).update(
            created_on=base + timedelta(minutes=index)
        )
        rows.append(row)

    response = api_client.get(
        f"{reverse('api:assistant:usage')}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["totals"]["requests"] == 25
    assert len(data["recent"]) == 20
    assert [item["id"] for item in data["recent"]] == [
        row.id for row in reversed(rows[-20:])
    ]


@pytest.mark.django_db
def test_chat_export_markdown_and_json(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    member, member_token = data_fixture.create_user_and_token()
    data_fixture.create_user_workspace(user=member, workspace=workspace)
    chat = KumaService().create_chat(user, workspace, title="My chat")
    chat.model = "qwen3:1.7b"
    chat.save()
    AssistantChatMessage.objects.create(
        chat=chat, role=AssistantChatMessage.Role.HUMAN, content="Hello Kuma"
    )
    AssistantChatMessage.objects.create(
        chat=chat,
        role=AssistantChatMessage.Role.AI,
        content="Hi there",
        feedback="up",
    )
    tool_call = AssistantToolCall.objects.create(
        chat=chat,
        name="create_rows",
        arguments={"table_id": 1, "rows": [{"Name": "Alice"}]},
        result={"rows": []},
        status=AssistantToolCall.Status.PENDING,
        requires_confirmation=True,
        summary="Create 1 row(s) in table 'Tasks'",
    )

    url = reverse("api:assistant:chat_export", kwargs={"chat_uuid": chat.uuid})
    response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 200
    assert response["Content-Type"] == "text/markdown; charset=utf-8"
    disposition = response["Content-Disposition"]
    assert disposition.startswith('attachment; filename="kuma-')
    assert disposition.endswith('.md"')
    markdown = response.content.decode("utf-8")
    assert "# My chat" in markdown
    assert "qwen3:1.7b" in markdown
    assert "### Human" in markdown
    assert "Hello Kuma" in markdown
    assert "### Kuma" in markdown
    assert "Hi there" in markdown
    assert "Feedback: up" in markdown
    assert "## Actions" in markdown
    assert "create_rows" in markdown
    assert "pending" in markdown
    assert "Create 1 row(s) in table 'Tasks'" in markdown
    assert '"table_id": 1' in markdown
    assert "Alice" in markdown

    # Explicit `format=md` works too (DRF must not treat it as a renderer).
    response = api_client.get(
        f"{url}?format=md", HTTP_AUTHORIZATION=f"JWT {token}"
    )
    assert response.status_code == 200
    assert response["Content-Type"] == "text/markdown; charset=utf-8"

    response = api_client.get(
        f"{url}?format=json", HTTP_AUTHORIZATION=f"JWT {token}"
    )
    assert response.status_code == 200
    assert response["Content-Type"] == "application/json"
    disposition = response["Content-Disposition"]
    assert disposition.startswith('attachment; filename="kuma-')
    assert disposition.endswith('.json"')
    data = json.loads(response.content.decode("utf-8"))
    assert set(data.keys()) == {"chat", "messages", "tool_calls", "exported_on"}
    assert data["chat"]["uuid"] == str(chat.uuid)
    assert data["chat"]["title"] == "My chat"
    assert data["chat"]["model"] == "qwen3:1.7b"
    assert data["chat"]["created_on"]
    assert data["chat"]["updated_on"]
    assert data["exported_on"]
    assert [message["role"] for message in data["messages"]] == ["human", "ai"]
    assert data["messages"][0]["content"] == "Hello Kuma"
    assert data["messages"][1]["feedback"] == "up"
    assert len(data["tool_calls"]) == 1
    exported_action = data["tool_calls"][0]
    assert exported_action["id"] == tool_call.id
    assert exported_action["name"] == "create_rows"
    assert exported_action["arguments"] == {
        "table_id": 1,
        "rows": [{"Name": "Alice"}],
    }
    assert exported_action["result"] == {"rows": []}
    assert exported_action["status"] == "pending"
    assert exported_action["requires_confirmation"] is True
    assert exported_action["summary"] == "Create 1 row(s) in table 'Tasks'"
    assert exported_action["created_on"]

    # Another user of the same workspace cannot export the chat.
    response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {member_token}")
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST"

    # An invalid format is rejected.
    response = api_client.get(
        f"{url}?format=xml", HTTP_AUTHORIZATION=f"JWT {token}"
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_INVALID_EXPORT_FORMAT"


@pytest.mark.django_db
def test_workspace_export_only_contains_current_user_chats(
    api_client, data_fixture
):
    user, token = data_fixture.create_user_and_token()
    other_user, other_token = data_fixture.create_user_and_token()
    outsider, outsider_token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    data_fixture.create_user_workspace(user=other_user, workspace=workspace)
    service = KumaService()
    chat = service.create_chat(user, workspace, title="User chat")
    AssistantChatMessage.objects.create(
        chat=chat, role=AssistantChatMessage.Role.HUMAN, content="My message"
    )
    other_chat = service.create_chat(other_user, workspace, title="Other chat")
    AssistantChatMessage.objects.create(
        chat=other_chat,
        role=AssistantChatMessage.Role.HUMAN,
        content="Other message",
    )

    url = reverse("api:assistant:export")
    response = api_client.get(
        f"{url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    assert response["Content-Type"] == "application/json"
    assert (
        response["Content-Disposition"]
        == f'attachment; filename="kuma-workspace-{workspace.id}-export.json"'
    )
    data = json.loads(response.content.decode("utf-8"))
    assert data["workspace_id"] == workspace.id
    assert data["exported_on"]
    assert len(data["chats"]) == 1
    exported_chat = data["chats"][0]
    assert exported_chat["chat"]["uuid"] == str(chat.uuid)
    assert exported_chat["chat"]["title"] == "User chat"
    assert exported_chat["messages"][0]["content"] == "My message"
    assert exported_chat["tool_calls"] == []

    response = api_client.get(
        f"{url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {other_token}",
    )
    assert response.status_code == 200
    other_data = json.loads(response.content.decode("utf-8"))
    assert [item["chat"]["uuid"] for item in other_data["chats"]] == [
        str(other_chat.uuid)
    ]

    response = api_client.get(
        f"{url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {outsider_token}",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"


@pytest.mark.django_db
def test_usage_recording_failure_does_not_break_sse(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace)
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})

    stream_response = FakeStreamResponse(
        _stream_lines(
            tokens=["Still ", "works"],
            done_usage={"prompt_eval_count": 10, "eval_count": 3},
        )
    )
    title_response = FakeResponse({"message": {"content": "Resilient title"}})
    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=[stream_response, title_response],
    ), patch(
        "baserow.core.assistant.service.record_usage",
        side_effect=RuntimeError("usage storage down"),
    ):
        response = api_client.post(
            url,
            {"message": "Hello", "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)

    assert response.status_code == 200
    tokens = [event["content"] for event in events if event["type"] == "token"]
    assert "".join(tokens) == "Still works"
    assert [event for event in events if event["type"] == "error"] == []
    done = [event for event in events if event["type"] == "done"][0]
    assert done["chat"]["title"] == "Resilient title"
    assert done["messages"][1]["content"] == "Still works"
    assert AssistantUsage.objects.count() == 0


@pytest.mark.django_db
def test_record_usage_is_tolerant_to_errors(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    with patch(
        "baserow.core.assistant.observability.AssistantUsage.objects.create",
        side_effect=RuntimeError("boom"),
    ):
        assert record_usage(workspace, user, None, "m", "answer", 1, 2) is None
    assert AssistantUsage.objects.count() == 0
