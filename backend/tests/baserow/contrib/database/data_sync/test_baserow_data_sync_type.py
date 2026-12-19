from unittest.mock import MagicMock, patch

import pytest

from baserow.contrib.database.data_sync.models import BaserowDataSync
from baserow.contrib.database.data_sync.registries import data_sync_type_registry
from baserow.contrib.database.fields.models import TextField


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
        "baserow.contrib.database.data_sync.baserow_data_sync_type.advocate.get",
        side_effect=fake_get,
    ):
        properties = sync_type.get_properties(instance)
        rows = sync_type.get_all_rows(instance)

    assert [p.key for p in properties] == ["field_1", "field_2"]
    assert [p.name for p in properties] == ["Name", "Status"]
    assert isinstance(properties[0].to_baserow_field(), TextField)
    assert len(rows) == 2
    assert rows[0]["field_1"] == "hello"
    assert rows[0]["field_2"] == "A"
    assert rows[1]["field_2"] is None
