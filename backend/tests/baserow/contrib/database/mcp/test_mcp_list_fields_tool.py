"""Tests for the list_fields MCP tool and service."""

import json

from django.db import transaction

import pytest
from asgiref.sync import async_to_sync
from mcp.shared.memory import (
    create_connected_server_and_client_session as client_session,
)

from baserow.contrib.database.mcp import services
from baserow.core.mcp import BaserowMCPServer, current_key


@pytest.mark.django_db
def test_list_fields_service(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=database)
    data_fixture.create_text_field(name="Name", table=table, primary=True)

    fields = services.list_fields(user, workspace, table.id)

    assert len(fields) == 1
    assert fields[0]["name"] == "Name"
    assert fields[0]["type"] == "text"


@pytest.mark.django_db
def test_call_tool_list_fields(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    data_fixture.create_text_field(name="Name", table=table, primary=True)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "list_fields", {"table_id": table.id}
                )
                data = json.loads(result.content[0].text)
                assert len(data) == 1
                assert data[0]["name"] == "Name"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)
