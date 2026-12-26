import json
from datetime import timedelta
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone

import pytest

from baserow.core.assistant.schedules import KumaScheduleService
from baserow.core.models import (
    AssistantChat,
    AssistantChatMessage,
    AssistantSchedule,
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
            raise Exception(f"status {self.status_code}")


def _stream_lines(tokens=()):
    lines = [
        json.dumps(
            {
                "message": {"role": "assistant", "content": token},
                "done": False,
            }
        )
        for token in tokens
    ]
    lines.append(
        json.dumps({"message": {"role": "assistant", "content": ""}, "done": True})
    )
    return lines


def _configure_workspace(workspace):
    workspace.generative_ai_models_settings = {
        "ollama": {"host": "http://ollama.test", "models": ["qwen3:1.7b"]}
    }
    workspace.save()


@pytest.mark.django_db
def test_schedule_crud_api(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    list_url = reverse("api:assistant:schedules")

    before = timezone.now()
    response = api_client.post(
        list_url,
        {
            "workspace_id": workspace.id,
            "name": "Daily report",
            "prompt": "Summarize the workspace tables.",
            "model": "qwen3:1.7b",
            "interval_minutes": 60,
        },
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    created = response.json()
    assert set(created.keys()) == {
        "id",
        "name",
        "prompt",
        "model",
        "interval_minutes",
        "enabled",
        "next_run_at",
        "last_run_at",
        "last_status",
        "last_result",
        "created_on",
    }
    assert created["name"] == "Daily report"
    assert created["prompt"] == "Summarize the workspace tables."
    assert created["model"] == "qwen3:1.7b"
    assert created["interval_minutes"] == 60
    assert created["enabled"] is True
    assert created["last_run_at"] is None
    assert created["last_status"] == ""
    assert created["last_result"] == ""
    schedule = AssistantSchedule.objects.get(id=created["id"])
    assert schedule.user_id == user.id
    assert schedule.workspace_id == workspace.id
    assert schedule.next_run_at >= before + timedelta(minutes=60)
    assert schedule.next_run_at <= timezone.now() + timedelta(minutes=60)

    response = api_client.get(
        f"{list_url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    listed = response.json()
    assert len(listed) == 1
    assert listed[0]["id"] == created["id"]

    detail_url = reverse(
        "api:assistant:schedule", kwargs={"schedule_id": created["id"]}
    )
    response = api_client.patch(
        detail_url,
        {"name": "Hourly report", "interval_minutes": 120, "enabled": False},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    updated = response.json()
    assert updated["name"] == "Hourly report"
    assert updated["interval_minutes"] == 120
    assert updated["enabled"] is False
    schedule.refresh_from_db()
    assert schedule.next_run_at >= before + timedelta(minutes=120)

    response = api_client.delete(detail_url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 204
    assert not AssistantSchedule.objects.filter(id=created["id"]).exists()


@pytest.mark.django_db
def test_schedule_default_values_api(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    response = api_client.post(
        reverse("api:assistant:schedules"),
        {
            "workspace_id": workspace.id,
            "name": "Default schedule",
            "prompt": "Do something.",
        },
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    data = response.json()
    assert data["model"] == ""
    assert data["interval_minutes"] == 1440
    assert data["enabled"] is True


@pytest.mark.django_db
def test_schedule_validation_api(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    url = reverse("api:assistant:schedules")
    headers = {"HTTP_AUTHORIZATION": f"JWT {token}"}

    for payload in (
        {"name": "", "prompt": "Prompt"},
        {"name": "   ", "prompt": "Prompt"},
        {"name": "Name", "prompt": ""},
        {"name": "Name", "prompt": "Prompt", "interval_minutes": 14},
        {"name": "Name", "prompt": "Prompt", "interval_minutes": 10081},
    ):
        response = api_client.post(
            url,
            {"workspace_id": workspace.id, **payload},
            format="json",
            **headers,
        )
        assert response.status_code == 400, (payload, response.content)
        assert response.json()["error"] == "ERROR_ASSISTANT_SCHEDULE_INVALID"

    response = api_client.post(
        url,
        {
            "workspace_id": workspace.id,
            "name": "Name",
            "prompt": "Prompt",
            "interval_minutes": 15,
        },
        format="json",
        **headers,
    )
    assert response.status_code == 200
    schedule_id = response.json()["id"]

    response = api_client.post(
        url,
        {
            "workspace_id": workspace.id,
            "name": "Name",
            "prompt": "Prompt",
            "interval_minutes": 10080,
        },
        format="json",
        **headers,
    )
    assert response.status_code == 200

    detail_url = reverse(
        "api:assistant:schedule", kwargs={"schedule_id": schedule_id}
    )
    response = api_client.patch(
        detail_url,
        {"prompt": "  "},
        format="json",
        **headers,
    )
    assert response.status_code == 400, response.content
    assert response.json()["error"] == "ERROR_ASSISTANT_SCHEDULE_INVALID"


@pytest.mark.django_db
def test_schedule_permissions(api_client, data_fixture):
    owner, owner_token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=owner)
    other_member, other_token = data_fixture.create_user_and_token()
    data_fixture.create_user_workspace(user=other_member, workspace=workspace)
    outsider, outsider_token = data_fixture.create_user_and_token()

    schedule = KumaScheduleService().create_schedule(
        owner,
        workspace,
        {"name": "Owner schedule", "prompt": "Hello"},
    )
    list_url = reverse("api:assistant:schedules")
    detail_url = reverse(
        "api:assistant:schedule", kwargs={"schedule_id": schedule.id}
    )
    run_url = reverse(
        "api:assistant:schedule_run", kwargs={"schedule_id": schedule.id}
    )

    # Another member of the workspace does not see the owner's schedules.
    response = api_client.get(
        f"{list_url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {other_token}",
    )
    assert response.status_code == 200
    assert response.json() == []

    for method, url, payload in (
        ("patch", detail_url, {"name": "Hacked"}),
        ("delete", detail_url, None),
        ("post", run_url, None),
    ):
        kwargs = {"format": "json"} if payload is not None else {}
        response = getattr(api_client, method)(
            url,
            payload,
            HTTP_AUTHORIZATION=f"JWT {other_token}",
            **kwargs,
        )
        assert response.status_code == 404, (method, url, response.content)
        assert response.json()["error"] == "ERROR_ASSISTANT_SCHEDULE_DOES_NOT_EXIST"

    # An outsider cannot access the workspace schedules.
    response = api_client.get(
        f"{list_url}?workspace_id={workspace.id}",
        HTTP_AUTHORIZATION=f"JWT {outsider_token}",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"

    response = api_client.post(
        list_url,
        {"workspace_id": workspace.id, "name": "X", "prompt": "Y"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {outsider_token}",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"

    response = api_client.get(
        f"{list_url}?workspace_id=999999",
        HTTP_AUTHORIZATION=f"JWT {owner_token}",
    )
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_GROUP_DOES_NOT_EXIST"

    assert AssistantSchedule.objects.filter(id=schedule.id).exists()


@pytest.mark.django_db
def test_run_schedule_creates_chat_and_updates_schedule(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    schedule = KumaScheduleService().create_schedule(
        user,
        workspace,
        {
            "name": "Daily report",
            "prompt": "Summarize my tables.",
            "model": "",
            "interval_minutes": 60,
        },
    )
    url = reverse("api:assistant:schedule_run", kwargs={"schedule_id": schedule.id})
    stream_response = FakeStreamResponse(_stream_lines(tokens=["There ", "are none."]))
    tags_response = FakeResponse(
        {"models": [{"name": "qwen3:1.7b"}]},
    )

    with patch(
        "baserow.core.assistant.service.requests.get",
        return_value=tags_response,
    ), patch(
        "baserow.core.assistant.service.requests.post",
        return_value=stream_response,
    ) as post:
        response = api_client.post(url, HTTP_AUTHORIZATION=f"JWT {token}")

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["last_status"] == "success"
    assert data["last_result"] == "There are none."
    assert data["last_run_at"] is not None
    schedule.refresh_from_db()
    assert schedule.last_status == "success"
    assert schedule.last_result == "There are none."
    assert schedule.last_run_at is not None
    assert schedule.next_run_at == schedule.last_run_at + timedelta(minutes=60)
    assert schedule.next_run_at > timezone.now()

    assert post.call_count == 1
    payload = post.call_args[1]["json"]
    assert payload["model"] == "qwen3:1.7b"
    assert payload["stream"] is True
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][-1] == {
        "role": "user",
        "content": "Summarize my tables.",
    }

    chat = AssistantChat.objects.get(user=user, workspace=workspace)
    assert chat.title == "Daily report"
    assert chat.model == "qwen3:1.7b"
    messages = list(AssistantChatMessage.objects.filter(chat=chat).order_by("id"))
    assert [(m.role, m.content) for m in messages] == [
        ("human", "Summarize my tables."),
        ("ai", "There are none."),
    ]


@pytest.mark.django_db
def test_run_schedule_records_provider_error(api_client, data_fixture):
    import requests

    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    schedule = KumaScheduleService().create_schedule(
        user,
        workspace,
        {"name": "Daily report", "prompt": "Summarize.", "model": "qwen3:1.7b"},
    )
    url = reverse("api:assistant:schedule_run", kwargs={"schedule_id": schedule.id})

    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=requests.RequestException("down"),
    ):
        response = api_client.post(url, HTTP_AUTHORIZATION=f"JWT {token}")

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["last_status"] == "error"
    assert "local Ollama server" in data["last_result"]
    assert len(data["last_result"]) <= 4000
    assert data["last_run_at"] is not None
    schedule.refresh_from_db()
    assert schedule.last_status == "error"
    assert schedule.next_run_at == schedule.last_run_at + timedelta(
        minutes=schedule.interval_minutes
    )
    assert AssistantChat.objects.count() == 0


@pytest.mark.django_db
def test_run_due_schedules_only_runs_due_enabled(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    service = KumaScheduleService()
    now = timezone.now()

    due_enabled = service.create_schedule(
        user,
        workspace,
        {"name": "Due", "prompt": "Due prompt", "model": "qwen3:1.7b"},
    )
    due_disabled = service.create_schedule(
        user,
        workspace,
        {
            "name": "Disabled",
            "prompt": "Disabled prompt",
            "model": "qwen3:1.7b",
            "enabled": False,
        },
    )
    future_enabled = service.create_schedule(
        user,
        workspace,
        {"name": "Future", "prompt": "Future prompt", "model": "qwen3:1.7b"},
    )
    AssistantSchedule.objects.filter(
        id__in=[due_enabled.id, due_disabled.id]
    ).update(next_run_at=now - timedelta(minutes=1))
    AssistantSchedule.objects.filter(id=future_enabled.id).update(
        next_run_at=now + timedelta(hours=1)
    )

    with patch(
        "baserow.core.assistant.service.requests.post",
        return_value=FakeStreamResponse(_stream_lines(tokens=["Done"])),
    ) as post:
        results = service.run_due_schedules()

    assert [schedule.id for schedule in results] == [due_enabled.id]
    assert post.call_count == 1
    due_enabled.refresh_from_db()
    due_disabled.refresh_from_db()
    future_enabled.refresh_from_db()
    assert due_enabled.last_status == "success"
    assert due_enabled.last_result == "Done"
    assert due_enabled.next_run_at > now
    assert due_disabled.last_status == ""
    assert due_disabled.last_run_at is None
    assert due_disabled.next_run_at < now
    assert future_enabled.last_status == ""
    assert future_enabled.last_run_at is None


@pytest.mark.django_db
def test_patch_interval_and_reenable_recomputes_next_run(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    service = KumaScheduleService()
    schedule = service.create_schedule(
        user,
        workspace,
        {"name": "Schedule", "prompt": "Prompt", "interval_minutes": 60},
    )
    detail_url = reverse(
        "api:assistant:schedule", kwargs={"schedule_id": schedule.id}
    )
    old_next_run = schedule.next_run_at

    # A PATCH that does not touch the interval keeps next_run_at unchanged.
    response = api_client.patch(
        detail_url,
        {"name": "Renamed"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    schedule.refresh_from_db()
    assert schedule.next_run_at == old_next_run

    # Changing the interval recomputes next_run_at.
    before = timezone.now()
    response = api_client.patch(
        detail_url,
        {"interval_minutes": 30},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    schedule.refresh_from_db()
    assert schedule.interval_minutes == 30
    assert schedule.next_run_at >= before + timedelta(minutes=30)
    assert schedule.next_run_at <= timezone.now() + timedelta(minutes=30)

    # Disabling keeps next_run_at, re-enabling recomputes it.
    disabled_next_run_dt = schedule.next_run_at
    response = api_client.patch(
        detail_url,
        {"enabled": False},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    schedule.refresh_from_db()
    assert schedule.enabled is False
    assert schedule.next_run_at == disabled_next_run_dt

    response = api_client.patch(
        detail_url,
        {"enabled": True},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    schedule.refresh_from_db()
    assert schedule.enabled is True
    assert schedule.next_run_at >= timezone.now() + timedelta(minutes=29)
    assert schedule.next_run_at > disabled_next_run_dt


@pytest.mark.django_db
def test_periodic_task_is_registered():
    from baserow.config.celery import app
    from baserow.core import tasks as core_tasks  # noqa: F401
    from baserow.core.assistant import tasks as assistant_tasks

    assert (
        "baserow.core.assistant.tasks.run_due_assistant_schedules" in app.tasks
    )

    class FakeSender:
        def __init__(self):
            self.calls = []

        def add_periodic_task(self, *args, **kwargs):
            self.calls.append((args, kwargs))

    sender = FakeSender()
    assistant_tasks.setup_periodic_assistant_schedule_tasks(sender)
    assert len(sender.calls) == 1
    args, kwargs = sender.calls[0]
    assert args[0] == 60.0
    assert (
        kwargs["name"]
        == "baserow.core.assistant.tasks.run_due_assistant_schedules"
    )
