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
        "baserow.contrib.database.data_sync.jira_data_sync_type.get_http_request_function",
        return_value=lambda method, url, headers=None, timeout=None: fake_get(url, headers=headers, timeout=timeout),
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


@pytest.mark.django_db
def test_jira_data_sync_falls_back_to_enhanced_search_on_gone(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    instance = JiraDataSync.objects.create(
        table=table,
        jira_url="https://example.atlassian.net",
        jira_email="dev@example.com",
        jira_token="token",
        jira_project_key="PROJ",
    )

    def issue(key):
        return {
            "key": key,
            "fields": {
                "summary": f"Summary {key}",
                "status": {"name": "Open"},
                "created": "2026-01-01T00:00:00.000+0000",
                "assignee": None,
            },
        }

    calls = []

    def fake_get(url, headers=None, timeout=None):
        calls.append(url)
        if "/rest/api/3/search?" in url:
            return _fake_response({}, status_code=410)
        if "/rest/api/3/search/jql?" not in url:
            raise AssertionError(f"unexpected url {url}")
        if "nextPageToken=next-token" in url:
            assert "startAt" not in url
            return _fake_response(
                {"issues": [issue("PROJ-2")], "isLast": True}
            )
        assert "PROJ" in url
        return _fake_response(
            {
                "issues": [issue("PROJ-1")],
                "nextPageToken": "next-token",
                "isLast": False,
            }
        )

    sync_type = data_sync_type_registry.get("jira")
    with patch(
        "baserow.contrib.database.data_sync.jira_data_sync_type.get_http_request_function",
        return_value=lambda method, url, headers=None, timeout=None: fake_get(
            url, headers=headers, timeout=timeout
        ),
    ):
        rows = sync_type.get_all_rows(instance)

    assert [row["key"] for row in rows] == ["PROJ-1", "PROJ-2"]
    assert rows[1]["summary"] == "Summary PROJ-2"
    assert len(calls) == 3
