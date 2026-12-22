"""Tests for the get_field MCP tool and service."""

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
def test_get_field_schema_service(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=database)
    field = data_fixture.create_text_field(name="Name", table=table, primary=True)

    schema = services.get_field_schema(user, workspace, field.id)

    assert schema["id"] == field.id
    assert schema["name"] == "Name"
    assert schema["type"] == "text"


@pytest.mark.django_db
def test_call_tool_get_field(data_fixture):
    endpoint = data_fixture.create_mcp_endpoint()
    database = data_fixture.create_database_application(workspace=endpoint.workspace)
    table = data_fixture.create_database_table(database=database)
    field = data_fixture.create_text_field(name="Name", table=table, primary=True)

    mcp = BaserowMCPServer()
    key_token = current_key.set(endpoint.key)

    try:

        async def inner():
            async with client_session(mcp._mcp_server) as client:
                result = await client.call_tool("get_field", {"field_id": field.id})
                data = json.loads(result.content[0].text)
                assert data["id"] == field.id
                assert data["name"] == "Name"

        with transaction.atomic():
            async_to_sync(inner)()
    finally:
        current_key.reset(key_token)
