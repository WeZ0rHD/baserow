"""Tests for the get_database MCP tool."""

import json

from django.db import transaction

import pytest
from asgiref.sync import async_to_sync
from mcp.shared.memory import (
    create_connected_server_and_client_session as client_session,
)

from baserow.core.mcp import BaserowMCPServer, current_key


@pytest.mark.django_db
def test_call_tool_get_database(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(
        workspace=endpoint.workspace, name="My DB"
    )

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool(
                    "get_database", {"database_id": database.id}
                )
                data = json.loads(result.content[0].text)
                assert data == {"id": database.id, "name": "My DB"}

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)
