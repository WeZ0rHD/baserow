"""Tests for static MCP table, database, and field tools."""

import json

from django.db import transaction

import pytest
from asgiref.sync import async_to_sync
from mcp.shared.memory import (
    create_connected_server_and_client_session as client_session,
)

from baserow.core.mcp import BaserowMCPServer, current_key

ENABLED_TOOL_NAMES = {
    "list_databases",
    "list_applications",
    "list_dashboards",
    "get_dashboard",
    "get_application",
    "get_database",
    "list_tables",
    "search_tables",
    "get_table_schema",
    "get_table",
    "list_table_rows",
    "get_row",
    "get_row_history",
    "list_row_comments",
    "create_row_comment",
    "delete_row_comment",
    "update_row_comment",
    "get_row_comment",
    "search_rows",
    "list_fields",
    "search_fields",
    "get_field",
    "list_views",
    "get_view",
    "list_view_filters",
    "list_view_sortings",
    "list_webhooks",
    "get_webhook",
    "list_workspace_users",
    "search_workspace_users",
    "get_workspace",
    "list_roles",
    "create_rows",
    "update_rows",
    "delete_rows",
}

DISABLED_TOOL_NAMES = {
    "create_database",
    "create_table",
    "update_table",
    "delete_table",
    "create_fields",
    "update_fields",
    "delete_fields",
}

ALL_TOOL_NAMES = ENABLED_TOOL_NAMES | DISABLED_TOOL_NAMES


@pytest.mark.django_db
def test_list_tools_returns_only_enabled_tools(data_fixture):
    """tools/list must return only enabled tools, hiding disabled ones."""
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    for _ in range(5):
        data_fixture.create_database_table(database=database)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.list_tools()
                names = {t.name for t in result.tools}
                assert names == ENABLED_TOOL_NAMES
                assert not names & DISABLED_TOOL_NAMES

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_databases(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db1 = data_fixture.create_database_application(workspace=workspace)
    db2 = data_fixture.create_database_application(workspace=workspace)
    # Different workspace — must not appear.
    data_fixture.create_database_application()

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("list_databases", {})
                data = json.loads(result.content[0].text)
                ids = [d["id"] for d in data]
                assert db1.id in ids
                assert db2.id in ids
                assert len(ids) == 2

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_create_database(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("create_database", {"name": "My DB"})
                data = json.loads(result.content[0].text)
                assert data["name"] == "My DB"
                assert isinstance(data["id"], int)

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_tables(data_fixture):
    user = data_fixture.create_user()
    workspace_1 = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace_1)

    database_1 = data_fixture.create_database_application(workspace=workspace_1)
    database_2 = data_fixture.create_database_application(workspace=workspace_1)
    database_3 = data_fixture.create_database_application()

    table_1 = data_fixture.create_database_table(database=database_1)
    table_2 = data_fixture.create_database_table(database=database_2)
    # Different workspace — must not appear.
    data_fixture.create_database_table(database=database_3)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("list_tables", {})
                data = json.loads(result.content[0].text)
                assert data == [
                    {
                        "id": table_1.id,
                        "name": table_1.name,
                        "order": table_1.order,
                        "database_id": table_1.database_id,
                    },
                    {
                        "id": table_2.id,
                        "name": table_2.name,
                        "order": table_2.order,
                        "database_id": table_2.database_id,
                    },
                ]

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_tables_filtered_by_database(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db1 = data_fixture.create_database_application(workspace=workspace)
    db2 = data_fixture.create_database_application(workspace=workspace)
    t1 = data_fixture.create_database_table(database=db1)
    data_fixture.create_database_table(database=db2)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("list_tables", {"database_id": db1.id})
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["id"] == t1.id

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_create_table(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db = data_fixture.create_database_application(workspace=workspace)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "create_table",
                    {
                        "database_id": db.id,
                        "name": "Orders",
                        "fields": [{"name": "Customer", "type": "text"}],
                    },
                )
                data = json.loads(result.content[0].text)
                assert data["name"] == "Orders"
                assert data["database_id"] == db.id
                assert isinstance(data["id"], int)
                field_names = [f["name"] for f in data["fields"]]
                assert "Customer" in field_names

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_update_table(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=db, name="Old Name")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "update_table", {"table_id": table.id, "name": "New Name"}
                )
                data = json.loads(result.content[0].text)
                assert data["name"] == "New Name"
                assert data["id"] == table.id

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_delete_table(data_fixture):
    from baserow.contrib.database.table.models import Table

    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=db)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("delete_table", {"table_id": table.id})
                assert result.content[0].text == "Table successfully deleted."

        with transaction.atomic():
            async_to_sync(inner)()

        assert not Table.objects.filter(id=table.id, trashed=False).exists()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_table_schema(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=db)
    data_fixture.create_text_field(name="Title", table=table, primary=True)
    data_fixture.create_number_field(name="Score", table=table)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_table_schema", {"table_ids": [table.id]}
                )
                schemas = json.loads(result.content[0].text)
                assert len(schemas) == 1
                schema = schemas[0]
                assert schema["id"] == table.id
                assert schema["name"] == table.name
                field_names = [f["name"] for f in schema["fields"]]
                assert "Title" in field_names
                assert "Score" in field_names

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_table_schema_excludes_other_workspace(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    other_table = data_fixture.create_database_table()  # different workspace

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_table_schema", {"table_ids": [other_table.id]}
                )
                schemas = json.loads(result.content[0].text)
                assert schemas == []

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_create_fields(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=db)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "create_fields",
                    {
                        "table_id": table.id,
                        "fields": [{"name": "Status", "type": "text"}],
                    },
                )
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["name"] == "Status"
                assert data[0]["type"] == "text"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_update_fields(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=db)
    field = data_fixture.create_text_field(name="Old Name", table=table)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "update_fields",
                    {"fields": [{"id": field.id, "name": "New Name"}]},
                )
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["name"] == "New Name"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_delete_fields(data_fixture):
    from baserow.contrib.database.fields.models import Field

    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    endpoint = data_fixture.create_mcp_endpoint(user=user, workspace=workspace)
    db = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=db)
    field = data_fixture.create_text_field(name="ToDelete", table=table)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "delete_fields", {"field_ids": [field.id]}
                )
                assert result.content[0].text == "Fields successfully deleted."

        with transaction.atomic():
            async_to_sync(inner)()

        assert not Field.objects.filter(id=field.id, trashed=False).exists()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_view(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)

    grid = data_fixture.create_grid_view(table=table, name="Grid")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("get_view", {"view_id": grid.id})

                data = json.loads(result.content[0].text)
                assert data["id"] == grid.id

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_table(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database, name="My Table")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("get_table", {"table_id": table.id})
                data = json.loads(result.content[0].text)
                assert data["id"] == table.id
                assert data["name"] == "My Table"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_search_tables(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    data_fixture.create_database_table(database=database, name="Alpha")
    data_fixture.create_database_table(database=database, name="Beta")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("search_tables", {"search": "Alp"})
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["name"] == "Alpha"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_row_history(data_fixture):
    from django.utils import timezone

    from baserow.contrib.database.rows.models import RowHistory

    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)

    model = table.get_model(attribute_names=True)
    row = model.objects.create()
    RowHistory.objects.create(
        user_id=endpoint.user.id,
        user_name="Dev",
        table=table,
        row_id=row.id,
        field_names=["Name"],
        fields_metadata={},
        action_uuid="00000000-0000-0000-0000-000000000000",
        action_type="update_rows",
        action_timestamp=timezone.now(),
        before_values={},
        after_values={},
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_row_history", {"table_id": table.id, "row_id": row.id}
                )
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["user_name"] == "Dev"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_applications(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    data_fixture.create_database_application(workspace=endpoint.workspace, name="DB")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("list_applications", {})
                data = json.loads(result.content[0].text)
                assert any(a["name"] == "DB" and a["type"] == "database" for a in data)

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_webhooks(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    webhook = data_fixture.create_table_webhook(
        table=table, url="http://localhost", request_method="POST"
    )
    webhook.events.create(event_type="rows.created")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("list_webhooks", {"table_id": table.id})
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["url"] == "http://localhost"
                assert data[0]["events"] == ["rows.created"]

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_dashboards(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    data_fixture.create_dashboard_application(workspace=endpoint.workspace, name="Dash")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("list_dashboards", {})
                data = json.loads(result.content[0].text)
                assert any(d["name"] == "Dash" for d in data)

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_search_workspace_users(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    member = data_fixture.create_user()

    data_fixture.create_user_workspace(
        user=member, workspace=endpoint.workspace, permissions="MEMBER"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "search_workspace_users", {"search": member.email}
                )
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["id"] == member.id

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_dashboard(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    dashboard = data_fixture.create_dashboard_application(
        workspace=endpoint.workspace, name="Dash"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_dashboard", {"dashboard_id": dashboard.id}
                )
                data = json.loads(result.content[0].text)
                assert data["id"] == dashboard.id
                assert data["name"] == "Dash"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_application(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(
        workspace=endpoint.workspace, name="App"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_application", {"application_id": database.id}
                )
                data = json.loads(result.content[0].text)
                assert data["id"] == database.id
                assert data["name"] == "App"
                assert data["type"] == "database"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_webhook(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    webhook = data_fixture.create_table_webhook(
        table=table, url="http://localhost", request_method="POST"
    )
    webhook.events.create(event_type="rows.created")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_webhook", {"webhook_id": webhook.id}
                )
                data = json.loads(result.content[0].text)
                assert data["id"] == webhook.id
                assert data["url"] == "http://localhost"
                assert data["events"] == ["rows.created"]

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_row_comments(data_fixture):
    from baserow.contrib.database.rows.comment_handler import RowCommentHandler

    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    model = table.get_model()
    row = model.objects.create()
    RowCommentHandler().create_comment(endpoint.user, table, row.id, "First comment")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "list_row_comments", {"table_id": table.id, "row_id": row.id}
                )
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["message"] == "First comment"
                assert data[0]["user_id"] == endpoint.user.id

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_create_row_comment(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    model = table.get_model()
    row = model.objects.create()

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "create_row_comment",
                    {
                        "table_id": table.id,
                        "row_id": row.id,
                        "message": "Hello from MCP",
                    },
                )
                data = json.loads(result.content[0].text)
                assert data["message"] == "Hello from MCP"
                assert data["user_id"] == endpoint.user.id

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_roles(data_fixture):
    from baserow.core.models import WorkspaceRole

    endpoint = data_fixture.create_mcp_endpoint()
    role = WorkspaceRole.objects.create(
        workspace=endpoint.workspace, name="Editor", permissions=["database.list"]
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("list_roles", {})
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["id"] == role.id
                assert data[0]["name"] == "Editor"
                assert data[0]["permissions"] == ["database.list"]

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_delete_row_comment(data_fixture):
    from baserow.contrib.database.rows.comment_handler import RowCommentHandler
    from baserow.contrib.database.rows.models import RowComment

    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    model = table.get_model()
    row = model.objects.create()
    comment = RowCommentHandler().create_comment(
        endpoint.user, table, row.id, "To delete"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "delete_row_comment", {"comment_id": comment.id}
                )
                data = json.loads(result.content[0].text)
                assert data == {"deleted": True, "id": comment.id}

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)

    assert RowComment.objects.filter(id=comment.id).count() == 0


@pytest.mark.django_db
def test_call_tool_update_row_comment(data_fixture):
    from baserow.contrib.database.rows.comment_handler import RowCommentHandler

    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    model = table.get_model()
    row = model.objects.create()
    comment = RowCommentHandler().create_comment(
        endpoint.user, table, row.id, "Old message"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "update_row_comment",
                    {"comment_id": comment.id, "message": "New message"},
                )
                data = json.loads(result.content[0].text)
                assert data == {"id": comment.id, "message": "New message"}

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_get_row_comment(data_fixture):
    from baserow.contrib.database.rows.comment_handler import RowCommentHandler

    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    model = table.get_model()
    row = model.objects.create()
    comment = RowCommentHandler().create_comment(
        endpoint.user, table, row.id, "Some message"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_row_comment", {"comment_id": comment.id}
                )
                data = json.loads(result.content[0].text)
                assert data["id"] == comment.id
                assert data["message"] == "Some message"
                assert data["row_id"] == row.id

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_search_fields(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    data_fixture.create_text_field(name="Email address", table=table)
    data_fixture.create_text_field(name="Phone", table=table)
    data_fixture.create_text_field(name="Email backup", table=table)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "search_fields", {"table_id": table.id, "query": "email"}
                )
                data = json.loads(result.content[0].text)
                names = {field["name"] for field in data}
                assert names == {"Email address", "Email backup"}

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_view_filters(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    field = data_fixture.create_text_field(name="Name", table=table)
    grid_view = data_fixture.create_grid_view(table=table)
    data_fixture.create_view_filter(
        view=grid_view, field=field, type="contains", value="test"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "list_view_filters", {"view_id": grid_view.id}
                )
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["field_id"] == field.id
                assert data[0]["field_name"] == "Name"
                assert data[0]["type"] == "contains"
                assert data[0]["value"] == "test"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)


@pytest.mark.django_db
def test_call_tool_list_view_sortings(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    field = data_fixture.create_text_field(name="Name", table=table)
    grid_view = data_fixture.create_grid_view(table=table)
    data_fixture.create_view_sort(
        view=grid_view, field=field, order="DESC", type="default"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "list_view_sortings", {"view_id": grid_view.id}
                )
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["field_id"] == field.id
                assert data[0]["field_name"] == "Name"
                assert data[0]["type"] == "default"
                assert data[0]["order"] == "DESC"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)
