from unittest.mock import MagicMock, patch

import pytest

from baserow.contrib.database.data_sync.models import HubspotDataSync
from baserow.contrib.database.data_sync.registries import data_sync_type_registry
from baserow.contrib.database.fields.models import DateField, TextField


def _fake_response(json_data, status_code=200):
    response = MagicMock()
    response.ok = status_code < 400
    response.status_code = status_code
    response.json.return_value = json_data
    return response


@pytest.mark.django_db
def test_hubspot_data_sync_get_properties_and_rows(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    instance = HubspotDataSync.objects.create(table=table, hubspot_token="token")

    contacts = {
        "results": [
            {
                "id": "1",
                "properties": {
                    "email": "a@b.c",
                    "firstname": "Alice",
                    "lastname": "A",
                    "createdate": "2026-01-01T00:00:00Z",
                    "lastmodifieddate": "2026-01-02T00:00:00Z",
                },
            },
            {
                "id": "2",
                "properties": {
                    "email": "d@e.f",
                    "firstname": "Bob",
                    "lastname": "B",
                    "createdate": "2026-02-01T00:00:00Z",
                    "lastmodifieddate": "2026-02-02T00:00:00Z",
                },
            },
        ],
        "paging": {},
    }

    def fake_get(url, headers=None, timeout=None):
        assert headers["Authorization"] == "Bearer token"
        assert "/crm/v3/objects/contacts" in url
        return _fake_response(contacts)

    sync_type = data_sync_type_registry.get("hubspot")

    with patch(
        "baserow.contrib.database.data_sync.hubspot_data_sync_type.get_http_request_function",
        return_value=lambda method, url, headers=None, timeout=None: fake_get(url, headers=headers, timeout=timeout),
    ):
        properties = sync_type.get_properties(instance)
        rows = sync_type.get_all_rows(instance)

    assert properties[0].unique_primary is True
    assert isinstance(properties[0].to_baserow_field(), TextField)
    assert isinstance(properties[4].to_baserow_field(), DateField)

    assert len(rows) == 2
    assert rows[0]["id"] == "1"
    assert rows[0]["email"] == "a@b.c"
    assert rows[1]["firstname"] == "Bob"
