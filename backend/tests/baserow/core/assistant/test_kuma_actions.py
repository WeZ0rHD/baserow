import json
from types import SimpleNamespace
from unittest.mock import patch

from django.urls import reverse

import pytest
import requests

from baserow.contrib.database.mcp import services as mcp
from baserow.core.assistant.service import KumaChatNotFound, KumaService
from baserow.core.models import AssistantToolCall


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


def _propose_via_sse(api_client, token, chat, tool_calls, message="Please do it"):
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})
    with patch(
        "baserow.core.assistant.service.requests.post",
        side_effect=[
            FakeStreamResponse(_stream_lines(tool_calls=tool_calls)),
            FakeStreamResponse(_stream_lines(tokens=["Please confirm."])),
            FakeResponse({"message": {"content": "Action title"}}),
        ],
    ):
        response = api_client.post(
            url,
            {"message": message, "model": "qwen3:1.7b"},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {token}",
        )
        events = _parse_sse(response)
    assert response.status_code == 200, response.content
    actions = [event["action"] for event in events if event["type"] == "action"]
    assert len(actions) == 1
    return actions[0], events


def _post_action(api_client, token, chat, tool_call_id, action):
    url = reverse(
        "api:assistant:action",
        kwargs={
            "chat_uuid": chat.uuid,
            "tool_call_id": tool_call_id,
            "action": action,
        },
    )
    return api_client.post(url, HTTP_AUTHORIZATION=f"JWT {token}")


def _get_journal(api_client, token, chat):
    url = reverse("api:assistant:chat_messages", kwargs={"chat_uuid": chat.uuid})
    response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 200
    return response.json()


def _assert_pending_action_persisted(api_client, token, chat, action, name):
    assert action["name"] == name
    assert action["status"] == "pending"
    assert action["requires_confirmation"] is True
    journal = _get_journal(api_client, token, chat)
    matching = [tc for tc in journal["tool_calls"] if tc["id"] == action["id"]]
    assert len(matching) == 1
    assert matching[0]["name"] == name
    assert matching[0]["status"] == "pending"


def _assert_double_action_fails(api_client, token, chat, action_id, action):
    response = _post_action(api_client, token, chat, action_id, action)
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_ASSISTANT_ACTION_FAILED"


@pytest.mark.django_db
def test_create_fields_proposal_reject_confirm_and_undo(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, _, _ = data_fixture.build_table(
        user=user,
        database=database,
        name="Tasks",
        columns=[("Name", "text")],
        rows=[],
    )
    chat = KumaService().create_chat(user, workspace)
    fields = [
        {"name": "Notes", "type": "long_text"},
        {"name": "Amount", "type": "number"},
        {"name": "Archived", "type": "boolean"},
    ]
    tool_calls = [
        {
            "function": {
                "name": "create_fields",
                "arguments": {"table_id": table.id, "fields": fields},
            }
        }
    ]

    action, _ = _propose_via_sse(api_client, token, chat, tool_calls)
    assert action["summary"] == "Create 3 field(s) in table 'Tasks'"
    assert action["result"]["preview"] is True
    assert [field["name"] for field in action["result"]["fields"]] == [
        "Notes",
        "Amount",
        "Archived",
    ]
    _assert_pending_action_persisted(
        api_client, token, chat, action, "create_fields"
    )
    assert [field["name"] for field in mcp.list_fields(user, workspace, table.id)] == [
        "Name"
    ]

    response = _post_action(api_client, token, chat, action["id"], "reject")
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert [field["name"] for field in mcp.list_fields(user, workspace, table.id)] == [
        "Name"
    ]
    _assert_double_action_fails(api_client, token, chat, action["id"], "confirm")
    _assert_double_action_fails(api_client, token, chat, action["id"], "undo")

    action2, _ = _propose_via_sse(api_client, token, chat, tool_calls)
    response = _post_action(api_client, token, chat, action2["id"], "confirm")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "confirmed"
    field_names = {
        field["name"] for field in mcp.list_fields(user, workspace, table.id)
    }
    assert field_names == {"Name", "Notes", "Amount", "Archived"}
    tool_call = AssistantToolCall.objects.get(id=action2["id"])
    assert tool_call.status == "confirmed"
    assert tool_call.undo_data["table_id"] == table.id
    assert len(tool_call.undo_data["field_ids"]) == 3
    assert len(tool_call.result["fields"]) == 3
    _assert_double_action_fails(api_client, token, chat, action2["id"], "confirm")

    response = _post_action(api_client, token, chat, action2["id"], "undo")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "undone"
    assert [field["name"] for field in mcp.list_fields(user, workspace, table.id)] == [
        "Name"
    ]
    tool_call = AssistantToolCall.objects.get(id=action2["id"])
    assert tool_call.status == "undone"
    assert tool_call.undo_data["undone"] is True
    _assert_double_action_fails(api_client, token, chat, action2["id"], "undo")


@pytest.mark.django_db
def test_create_view_proposal_reject_confirm_and_undo(api_client, data_fixture):
    from baserow.contrib.database.views.models import FormView, View

    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, _, _ = data_fixture.build_table(
        user=user,
        database=database,
        name="Tasks",
        columns=[("Name", "text")],
        rows=[],
    )
    chat = KumaService().create_chat(user, workspace)
    baseline = mcp.list_views(user, workspace, table.id)

    tool_calls = [
        {
            "function": {
                "name": "create_view",
                "arguments": {
                    "table_id": table.id,
                    "name": "Intake form",
                    "type": "form",
                },
            }
        }
    ]
    action, _ = _propose_via_sse(api_client, token, chat, tool_calls)
    assert action["summary"] == "Create view 'Intake form' (form) in table 'Tasks'"
    assert action["result"]["preview"] is True
    assert action["result"]["view"] == {"name": "Intake form", "type": "form"}
    _assert_pending_action_persisted(api_client, token, chat, action, "create_view")
    assert mcp.list_views(user, workspace, table.id) == baseline

    response = _post_action(api_client, token, chat, action["id"], "reject")
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert mcp.list_views(user, workspace, table.id) == baseline
    _assert_double_action_fails(api_client, token, chat, action["id"], "confirm")
    _assert_double_action_fails(api_client, token, chat, action["id"], "undo")

    action2, _ = _propose_via_sse(api_client, token, chat, tool_calls)
    response = _post_action(api_client, token, chat, action2["id"], "confirm")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "confirmed"
    views = mcp.list_views(user, workspace, table.id)
    created = [view for view in views if view["name"] == "Intake form"]
    assert len(created) == 1
    assert created[0]["type"] == "form"
    view_id = created[0]["id"]
    assert FormView.objects.filter(id=view_id, table=table).exists()
    tool_call = AssistantToolCall.objects.get(id=action2["id"])
    assert tool_call.status == "confirmed"
    assert tool_call.undo_data["table_id"] == table.id
    assert tool_call.undo_data["view_id"] == view_id
    assert tool_call.undo_data["view_type"] == "form"
    _assert_double_action_fails(api_client, token, chat, action2["id"], "confirm")

    response = _post_action(api_client, token, chat, action2["id"], "undo")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "undone"
    assert mcp.list_views(user, workspace, table.id) == baseline
    assert not View.objects.filter(id=view_id).exists()
    tool_call = AssistantToolCall.objects.get(id=action2["id"])
    assert tool_call.status == "undone"
    assert tool_call.undo_data["undone"] is True
    _assert_double_action_fails(api_client, token, chat, action2["id"], "undo")


@pytest.mark.django_db
def test_create_view_supports_registered_view_types(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, _, _ = data_fixture.build_table(
        user=user,
        database=database,
        name="Tasks",
        columns=[("Name", "text")],
        rows=[],
    )
    service = KumaService()
    chat = service.create_chat(user, workspace)
    for view_type in ("grid", "gallery", "form", "kanban", "calendar", "timeline"):
        result, _ = service.run_tool_call(
            user,
            workspace,
            chat,
            "create_view",
            {"table_id": table.id, "name": f"View {view_type}", "type": view_type},
        )
        assert result["status"] == "pending_confirmation"
        action_id = result["action_id"]
        tool_call = service.confirm_tool_call(user, chat.uuid, action_id)
        assert tool_call.status == "confirmed"
        assert any(
            view["id"] == tool_call.undo_data["view_id"] and view["type"] == view_type
            for view in mcp.list_views(user, workspace, table.id)
        )
        undone = service.undo_tool_call(user, chat.uuid, action_id)
        assert undone.status == "undone"
        assert all(
            view["id"] != tool_call.undo_data["view_id"]
            for view in mcp.list_views(user, workspace, table.id)
        )


@pytest.mark.django_db
def test_create_dashboard_proposal_reject_confirm_and_undo(api_client, data_fixture):
    from baserow.contrib.dashboard.models import Dashboard

    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace)
    assert mcp.list_dashboards(user, workspace) == []
    tool_calls = [
        {
            "function": {
                "name": "create_dashboard",
                "arguments": {"name": "Sales overview"},
            }
        }
    ]

    action, _ = _propose_via_sse(api_client, token, chat, tool_calls)
    assert action["summary"] == "Create dashboard 'Sales overview'"
    assert action["result"]["preview"] is True
    assert action["result"]["name"] == "Sales overview"
    assert action["result"]["type"] == "dashboard"
    _assert_pending_action_persisted(
        api_client, token, chat, action, "create_dashboard"
    )
    assert mcp.list_dashboards(user, workspace) == []

    response = _post_action(api_client, token, chat, action["id"], "reject")
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert mcp.list_dashboards(user, workspace) == []
    _assert_double_action_fails(api_client, token, chat, action["id"], "confirm")
    _assert_double_action_fails(api_client, token, chat, action["id"], "undo")

    action2, _ = _propose_via_sse(api_client, token, chat, tool_calls)
    response = _post_action(api_client, token, chat, action2["id"], "confirm")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "confirmed"
    dashboards = mcp.list_dashboards(user, workspace)
    assert len(dashboards) == 1
    assert dashboards[0]["name"] == "Sales overview"
    dashboard = Dashboard.objects.get(id=dashboards[0]["id"])
    assert dashboard.workspace_id == workspace.id
    tool_call = AssistantToolCall.objects.get(id=action2["id"])
    assert tool_call.status == "confirmed"
    assert tool_call.undo_data["application_id"] == dashboard.id
    assert tool_call.undo_data["application_type"] == "dashboard"
    _assert_double_action_fails(api_client, token, chat, action2["id"], "confirm")

    response = _post_action(api_client, token, chat, action2["id"], "undo")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "undone"
    assert mcp.list_dashboards(user, workspace) == []
    assert not Dashboard.objects.filter(id=dashboard.id).exists()
    tool_call = AssistantToolCall.objects.get(id=action2["id"])
    assert tool_call.status == "undone"
    assert tool_call.undo_data["undone"] is True
    _assert_double_action_fails(api_client, token, chat, action2["id"], "undo")


@pytest.mark.django_db
def test_create_database_schema_proposal_reject_confirm_and_undo(
    api_client, data_fixture
):
    from baserow.contrib.database.table.models import Table
    from baserow.core.models import Application

    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    _configure_workspace(workspace)
    chat = KumaService().create_chat(user, workspace)
    arguments = {
        "name": "CRM",
        "tables": [
            {
                "name": "Contacts",
                "fields": [
                    {"name": "Email", "type": "email"},
                    {"name": "Company", "type": "text"},
                ],
            },
            {
                "name": "Deals",
                "fields": [
                    {"name": "Amount", "type": "number"},
                    {"name": "Closed", "type": "boolean"},
                ],
            },
        ],
    }
    tool_calls = [
        {"function": {"name": "create_database_schema", "arguments": arguments}}
    ]

    action, _ = _propose_via_sse(api_client, token, chat, tool_calls)
    assert action["summary"] == (
        "Create database 'CRM' with 2 table(s): Contacts, Deals"
    )
    assert action["result"]["preview"] is True
    assert action["result"]["database_name"] == "CRM"
    assert [table["name"] for table in action["result"]["tables"]] == [
        "Contacts",
        "Deals",
    ]
    assert [
        [field["name"] for field in table["fields"]]
        for table in action["result"]["tables"]
    ] == [["Email", "Company"], ["Amount", "Closed"]]
    _assert_pending_action_persisted(
        api_client, token, chat, action, "create_database_schema"
    )
    assert mcp.list_databases(user, workspace) == []
    assert Table.objects.filter(database__workspace=workspace).count() == 0

    response = _post_action(api_client, token, chat, action["id"], "reject")
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert mcp.list_databases(user, workspace) == []
    _assert_double_action_fails(api_client, token, chat, action["id"], "confirm")
    _assert_double_action_fails(api_client, token, chat, action["id"], "undo")

    action2, _ = _propose_via_sse(api_client, token, chat, tool_calls)
    response = _post_action(api_client, token, chat, action2["id"], "confirm")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "confirmed"
    databases = mcp.list_databases(user, workspace)
    assert len(databases) == 1
    database = databases[0]
    assert database.name == "CRM"
    tables = mcp.list_tables(user, workspace, database_id=database.id)
    assert sorted(table.name for table in tables) == ["Contacts", "Deals"]
    fields_by_table = {
        table.name: {field["name"] for field in mcp.list_fields(user, workspace, table.id)}
        for table in tables
    }
    assert fields_by_table["Contacts"] == {"Name", "Email", "Company"}
    assert fields_by_table["Deals"] == {"Name", "Amount", "Closed"}
    tool_call = AssistantToolCall.objects.get(id=action2["id"])
    assert tool_call.status == "confirmed"
    assert tool_call.undo_data["database_id"] == database.id
    assert sorted(table["name"] for table in tool_call.undo_data["tables"]) == [
        "Contacts",
        "Deals",
    ]
    assert tool_call.result["database"]["id"] == database.id
    _assert_double_action_fails(api_client, token, chat, action2["id"], "confirm")

    response = _post_action(api_client, token, chat, action2["id"], "undo")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == "undone"
    assert mcp.list_databases(user, workspace) == []
    assert not Application.objects.filter(id=database.id).exists()
    assert mcp.list_tables(user, workspace, database_id=database.id) == []
    tool_call = AssistantToolCall.objects.get(id=action2["id"])
    assert tool_call.status == "undone"
    assert tool_call.undo_data["undone"] is True
    _assert_double_action_fails(api_client, token, chat, action2["id"], "undo")


@pytest.mark.django_db
def test_create_actions_invalid_arguments_are_journaled_as_errors(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, _, _ = data_fixture.build_table(
        user=user,
        database=database,
        name="Tasks",
        columns=[("Name", "text")],
        rows=[],
    )
    service = KumaService()
    chat = service.create_chat(user, workspace)
    initial_fields = [field["name"] for field in mcp.list_fields(user, workspace, table.id)]
    initial_views = mcp.list_views(user, workspace, table.id)
    initial_dashboards = mcp.list_dashboards(user, workspace)
    initial_databases = [db.id for db in mcp.list_databases(user, workspace)]

    cases = [
        (
            "create_fields",
            {"table_id": table.id, "fields": []},
            "non-empty list",
        ),
        (
            "create_fields",
            {"table_id": table.id, "fields": [{"name": " ", "type": "text"}]},
            "non-empty 'name'",
        ),
        (
            "create_fields",
            {"table_id": table.id, "fields": [{"name": "X", "type": "unknown"}]},
            "Unsupported field type",
        ),
        (
            "create_fields",
            {"table_id": table.id, "fields": [{"name": "Name", "type": "text"}]},
            "already exists in the table",
        ),
        (
            "create_fields",
            {
                "table_id": table.id,
                "fields": [
                    {"name": "X", "type": "text"},
                    {"name": "x", "type": "text"},
                ],
            },
            "Duplicate field name",
        ),
        (
            "create_fields",
            {"table_id": 999999, "fields": [{"name": "X", "type": "text"}]},
            "was not found in this workspace",
        ),
        ("create_fields", "not-an-object", "must be an object"),
        (
            "create_view",
            {"table_id": table.id, "name": "View", "type": "pie"},
            "must be one of",
        ),
        (
            "create_view",
            {"table_id": table.id, "name": "  ", "type": "grid"},
            "non-empty string",
        ),
        (
            "create_view",
            {"name": "View", "type": "grid"},
            "Missing required argument 'table_id'",
        ),
        ("create_dashboard", {"name": ""}, "non-empty string"),
        ("create_dashboard", {}, "non-empty string"),
        (
            "create_database_schema",
            {"name": "DB", "tables": []},
            "non-empty list",
        ),
        (
            "create_database_schema",
            {
                "name": "DB",
                "tables": [
                    {"name": "A", "fields": []},
                    {"name": "a", "fields": []},
                ],
            },
            "Duplicate table name",
        ),
        (
            "create_database_schema",
            {
                "name": "DB",
                "tables": [
                    {"name": "A", "fields": [{"name": "Name", "type": "text"}]}
                ],
            },
            "reserved for the primary field",
        ),
        (
            "create_database_schema",
            {
                "name": "DB",
                "tables": [
                    {"name": "A", "fields": [{"name": "X", "type": "bad_type"}]}
                ],
            },
            "Unsupported field type",
        ),
        (
            "create_database_schema",
            {
                "name": "DB",
                "tables": [
                    {
                        "name": "A",
                        "fields": [
                            {"name": "X", "type": "text"},
                            {"name": "X", "type": "number"},
                        ],
                    }
                ],
            },
            "Duplicate field name",
        ),
        (
            "create_database_schema",
            {"name": "", "tables": [{"name": "A", "fields": []}]},
            "non-empty string",
        ),
    ]

    for tool_name, arguments, expected_message in cases:
        result, events = service.run_tool_call(
            user, workspace, chat, tool_name, arguments
        )
        assert "error" in result, (tool_name, arguments, result)
        assert expected_message in result["error"]
        assert not any(event["type"] == "action" for event in events)
        tool_call = AssistantToolCall.objects.filter(chat=chat).order_by("id").last()
        assert tool_call.name == tool_name
        assert tool_call.status == "error"
        assert tool_call.requires_confirmation is False

    assert [field["name"] for field in mcp.list_fields(user, workspace, table.id)] == (
        initial_fields
    )
    assert mcp.list_views(user, workspace, table.id) == initial_views
    assert mcp.list_dashboards(user, workspace) == initial_dashboards
    assert [db.id for db in mcp.list_databases(user, workspace)] == initial_databases


@pytest.mark.django_db
def test_create_actions_enforce_workspace_permissions(api_client, data_fixture):
    owner, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=owner)
    _configure_workspace(workspace)
    other_workspace = data_fixture.create_workspace(user=owner)
    other_database = data_fixture.create_database_application(
        user=owner, workspace=other_workspace
    )
    other_table, _, _ = data_fixture.build_table(
        user=owner,
        database=other_database,
        name="Other",
        columns=[("Name", "text")],
        rows=[],
    )
    service = KumaService()
    chat = service.create_chat(owner, workspace)

    result, _ = service.run_tool_call(
        owner,
        workspace,
        chat,
        "create_fields",
        {
            "table_id": other_table.id,
            "fields": [{"name": "Leak", "type": "text"}],
        },
    )
    assert "error" in result
    assert "not found in this workspace" in result["error"]
    assert "Leak" not in {
        field["name"] for field in mcp.list_fields(owner, other_workspace, other_table.id)
    }

    result, _ = service.run_tool_call(
        owner,
        workspace,
        chat,
        "create_view",
        {"table_id": other_table.id, "name": "Leak", "type": "grid"},
    )
    assert "error" in result
    assert "not found in this workspace" in result["error"]
    assert mcp.list_views(owner, other_workspace, other_table.id) == []

    outsider, outsider_token = data_fixture.create_user_and_token()
    for tool_name, arguments in (
        ("create_dashboard", {"name": "Intruder"}),
        (
            "create_database_schema",
            {
                "name": "Intruder DB",
                "tables": [{"name": "T", "fields": []}],
            },
        ),
    ):
        result, _ = service.run_tool_call(
            outsider, workspace, chat, tool_name, arguments
        )
        assert "error" in result
        assert "not a member of this workspace" in result["error"]
    assert mcp.list_dashboards(owner, workspace) == []
    assert mcp.list_databases(owner, workspace) == []

    # A valid pending action on the owner's chat cannot be confirmed by an outsider.
    result, _ = service.run_tool_call(
        owner, workspace, chat, "create_dashboard", {"name": "Owner dashboard"}
    )
    assert result["status"] == "pending_confirmation"
    action_id = result["action_id"]
    response = _post_action(api_client, outsider_token, chat, action_id, "confirm")
    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST"
    with pytest.raises(KumaChatNotFound):
        service.confirm_tool_call(outsider, chat.uuid, action_id)
    assert AssistantToolCall.objects.get(id=action_id).status == "pending"
    assert mcp.list_dashboards(owner, workspace) == []


@pytest.mark.django_db
def test_cloud_dispatch_exposes_action_tools(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    chat = KumaService().create_chat(user, workspace)
    expected_tools = {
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
    captured = {}

    class FakeAgent:
        def __init__(self, ai_model, **kwargs):
            captured["tools"] = kwargs["tools"]

        def run_sync(self, prompt, deps, usage_limits):
            return SimpleNamespace(output="Cloud answer")

    class FakeModelType:
        def is_enabled(self, workspace):
            return True

        def get_ai_model(self, model_name, workspace):
            return object()

    service = KumaService()
    with patch.object(KumaService, "get_model_type", return_value=FakeModelType()):
        with patch("pydantic_ai.Agent", FakeAgent):
            events = service._run_cloud_answer(
                "openai",
                "gpt-4o-mini",
                user,
                workspace,
                [{"role": "user", "content": "Hello"}],
                "You are a test assistant.",
                chat,
                [],
            )
    assert events == [{"type": "token", "content": "Cloud answer"}]
    assert {tool.name for tool in captured["tools"]} == expected_tools
    assert {
        tool["function"]["name"] for tool in service.TOOL_DEFINITIONS
    } == expected_tools
    system_prompt = service.get_system_prompt(user, workspace)
    for name in (
        "create_fields",
        "create_view",
        "create_dashboard",
        "create_database_schema",
    ):
        assert name in system_prompt

@pytest.mark.django_db(transaction=True)
def test_create_fields_undo_works_without_outer_transaction(data_fixture):
    from baserow.contrib.database.mcp import services as mcp

    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(user=user, workspace=workspace)
    table, _, _ = data_fixture.build_table(
        user=user,
        database=database,
        name="Tasks",
        columns=[("Name", "text")],
        rows=[],
    )
    service = KumaService()
    chat = service.create_chat(user, workspace)
    result, _ = service.run_tool_call(
        user,
        workspace,
        chat,
        "create_fields",
        {"table_id": table.id, "fields": [{"name": "Budget", "type": "number"}]},
    )
    action_id = result["action_id"]
    confirmed = service.confirm_tool_call(user, chat.uuid, action_id)
    assert confirmed.status == "confirmed"
    assert "Budget" in [
        field["name"] for field in mcp.list_fields(user, workspace, table.id)
    ]
    undone = service.undo_tool_call(user, chat.uuid, action_id)
    assert undone.status == "undone"
    assert "Budget" not in [
        field["name"] for field in mcp.list_fields(user, workspace, table.id)
    ]
