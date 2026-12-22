"""Tests for the search_rows MCP tool."""

import json

from django.db import transaction

import pytest
from asgiref.sync import async_to_sync
from mcp.shared.memory import (
    create_connected_server_and_client_session as client_session,
)

from baserow.core.mcp import BaserowMCPServer, current_key


@pytest.mark.django_db
def test_call_tool_search_rows(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    data_fixture.create_text_field(name="Name", table=table, primary=True)
    model = table.get_model(attribute_names=True)
    model.objects.create(name="Car")
    model.objects.create(name="Boat")

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "search_rows", {"table_id": table.id, "search": "Car"}
                )
                data = json.loads(result.content[0].text)
                assert data["count"] == 1
                assert data["results"][0]["Name"] == "Car"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)
