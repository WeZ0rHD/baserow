"""Tests for per-endpoint MCP tool availability."""

from django.db import transaction

import pytest
from asgiref.sync import async_to_sync
from mcp.shared.memory import (
    create_connected_server_and_client_session as client_session,
)

from baserow.core.mcp import BaserowMCPServer, current_key


@pytest.mark.django_db
def test_list_tools_respects_endpoint_enabled_tools(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    endpoint.enabled_tools = ["create_rows", "list_fields"]
    endpoint.save()

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.list_tools()
                names = {tool.name for tool in result.tools}
                assert names == {"create_rows", "list_fields"}

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)
