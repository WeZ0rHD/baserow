from unittest.mock import MagicMock, patch

import pytest

from baserow.contrib.database.data_sync.models import JiraDataSync
from baserow.contrib.database.data_sync.registries import data_sync_type_registry
from baserow.contrib.database.fields.models import DateField, TextField


def _fake_response(json_data, status_code=200):
    response = MagicMock()
    response.ok = status_code < 400
    response.status_code = status_code
    response.json.return_value = json_data
    return response


@pytest.mark.django_db
def test_jira_data_sync_get_properties_and_rows(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    instance = JiraDataSync.objects.create(
        table=table,
        jira_url="https://example.atlassian.net",
        jira_email="dev@example.com",
        jira_token="token",
        jira_project_key="PROJ",
    )

    payload = {
        "total": 1,
        "issues": [
            {
                "key": "PROJ-1",
                "fields": {
                    "summary": "First issue",
                    "status": {"name": "In progress"},
                    "created": "2026-01-01T00:00:00.000+0000",
                    "assignee": {"displayName": "Alice"},
                },
            }
        ],
    }

    def fake_get(url, headers=None, timeout=None):
        assert headers["Authorization"].startswith("Basic ")
        assert url.startswith("https://example.atlassian.net/rest/api/3/search")
        assert "PROJ" in url
        return _fake_response(payload)

    sync_type = data_sync_type_registry.get("jira")

    with patch(
        "baserow.contrib.database.data_sync.jira_data_sync_type.advocate.get",
        side_effect=fake_get,
    ):
        properties = sync_type.get_properties(instance)
        rows = sync_type.get_all_rows(instance)

    assert [p.key for p in properties] == [
        "key",
        "summary",
        "status",
        "created",
        "assignee",
    ]
    assert properties[0].unique_primary is True
    assert isinstance(properties[0].to_baserow_field(), TextField)
    assert isinstance(properties[3].to_baserow_field(), DateField)

    assert len(rows) == 1
    assert rows[0]["key"] == "PROJ-1"
    assert rows[0]["status"] == "In progress"
    assert rows[0]["assignee"] == "Alice"
