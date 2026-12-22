"""Tests for the list_workspace_users MCP tool."""

import json

from django.db import transaction

import pytest
from asgiref.sync import async_to_sync
from mcp.shared.memory import (
    create_connected_server_and_client_session as client_session,
)

from baserow.core.mcp import BaserowMCPServer, current_key


@pytest.mark.django_db
def test_call_tool_list_workspace_users(data_fixture):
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
                result = await client.call_tool("list_workspace_users", {})
                data = json.loads(result.content[0].text)
                ids = {user["id"] for user in data}
                assert endpoint.user.id in ids
                assert member.id in ids

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)
