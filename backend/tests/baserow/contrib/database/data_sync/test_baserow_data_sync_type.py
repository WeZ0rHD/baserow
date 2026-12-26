from unittest.mock import MagicMock, patch

import pytest

from baserow.contrib.database.data_sync.models import BaserowDataSync
from baserow.contrib.database.data_sync.registries import data_sync_type_registry
from baserow.contrib.database.fields.models import NumberField, TextField


def _fake_response(json_data):
    response = MagicMock()
    response.ok = True
    response.status_code = 200
    response.json.return_value = json_data
    return response


@pytest.mark.django_db
def test_baserow_data_sync_get_properties_and_rows(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    instance = BaserowDataSync.objects.create(
        table=table,
        baserow_url="https://remote.example.com",
        baserow_token="token",
        baserow_table_id=42,
    )

    remote_fields = [
        {"id": 1, "name": "Name", "type": "text"},
        {"id": 2, "name": "Status", "type": "single_select"},
    ]
    remote_rows = {
        "count": 2,
        "results": [
            {"id": 1, "field_1": "hello", "field_2": {"id": 1, "value": "A"}},
            {"id": 2, "field_1": "world", "field_2": None},
        ],
    }

    def fake_get(url, headers=None, timeout=None):
        assert headers["Authorization"] == "Token token"
        if "/api/database/fields/table/42/" in url:
            return _fake_response(remote_fields)
        if "/api/database/rows/table/42/" in url:
            return _fake_response(remote_rows)
        raise AssertionError(f"unexpected url {url}")

    sync_type = data_sync_type_registry.get("baserow")

    with patch(
        "baserow.contrib.database.data_sync.baserow_data_sync_type.get_http_request_function",
        return_value=lambda method, url, headers=None, timeout=None: fake_get(url, headers=headers, timeout=timeout),
    ):
        properties = sync_type.get_properties(instance)
        rows = sync_type.get_all_rows(instance)

    assert [p.key for p in properties] == ["id", "field_1", "field_2"]
    assert [p.name for p in properties] == ["ID", "Name", "Status"]
    assert [p.unique_primary for p in properties] == [True, False, False]
    assert isinstance(properties[0].to_baserow_field(), NumberField)
    assert isinstance(properties[1].to_baserow_field(), TextField)
    assert len(rows) == 2
    assert rows[0]["field_1"] == "hello"
    assert rows[0]["field_2"] == "A"
    assert rows[1]["field_2"] is None

@pytest.mark.django_db
def test_baserow_data_sync_type_can_create_table(data_fixture):
    from baserow.contrib.database.data_sync.handler import DataSyncHandler

    user = data_fixture.create_user()
    database = data_fixture.create_database_application(user=user)
    remote_fields = [
        {"id": 1, "name": "Name", "type": "text"},
        {"id": 2, "name": "Status", "type": "single_select"},
    ]

    with patch(
        "baserow.contrib.database.data_sync.baserow_data_sync_type.get_http_request_function",
        return_value=lambda method, url, headers=None, timeout=None: _fake_response(
            remote_fields
        ),
    ):
        data_sync = DataSyncHandler().create_data_sync_table(
            user=user,
            database=database,
            table_name="Synced",
            type_name="baserow",
            synced_properties=["field_1", "field_2"],
            baserow_url="https://remote.example.com",
            baserow_token="token",
            baserow_table_id=42,
        )

    fields = {
        field.name: field
        for field in data_sync.table.field_set.all()
    }
    assert set(fields) == {"ID", "Name", "Status"}
    assert fields["ID"].primary is True
    assert fields["ID"].read_only is True
    assert fields["Name"].primary is False


def test_data_sync_property_is_equal_normalizes_dates():
    from datetime import date, datetime, timezone

    from baserow.contrib.database.data_sync.baserow_data_sync_type import (
        BaserowDataSyncProperty,
    )

    prop = BaserowDataSyncProperty("created", "Created", "date")
    assert prop.is_equal(
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        "2026-01-01T00:00:00.000+0000",
    )
    assert prop.is_equal(
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        "2026-01-01T02:00:00+02:00",
    )
    assert prop.is_equal(
        datetime(2026, 1, 1, tzinfo=timezone.utc), "2026-01-01T00:00:00Z"
    )
    assert not prop.is_equal(
        datetime(2026, 1, 1, tzinfo=timezone.utc), "2026-01-02T00:00:00Z"
    )
    assert prop.is_equal(date(2026, 1, 1), "2026-01-01")
    assert prop.is_equal(date(2026, 1, 1), "2026-01-01T00:00:00Z")
    assert not prop.is_equal(date(2026, 1, 1), "2026-01-02")
    assert prop.is_equal("hello", "hello")
    assert not prop.is_equal("hello", "world")
    assert not prop.is_equal(None, "2026-01-01")
