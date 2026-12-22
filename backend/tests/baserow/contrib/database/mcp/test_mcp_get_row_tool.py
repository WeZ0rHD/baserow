"""Tests for the get_row MCP tool."""

import json

from django.db import transaction

import pytest
from asgiref.sync import async_to_sync
from mcp.shared.memory import (
    create_connected_server_and_client_session as client_session,
)

from baserow.core.mcp import BaserowMCPServer, current_key


@pytest.mark.django_db
def test_call_tool_get_row(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    data_fixture.create_text_field(name="Name", table=table, primary=True)
    model = table.get_model(attribute_names=True)
    row = model.objects.create(name="Row 1")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_row", {"table_id": table.id, "row_id": row.id}
                )
                data = json.loads(result.content[0].text)
                assert data["id"] == row.id
                assert data["Name"] == "Row 1"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)
