from unittest.mock import MagicMock, patch

import pytest

from baserow.contrib.database.data_sync.models import GitlabDataSync
from baserow.contrib.database.data_sync.registries import data_sync_type_registry
from baserow.contrib.database.fields.models import NumberField, TextField


def _fake_response(json_data, status_code=200):
    response = MagicMock()
    response.ok = status_code < 400
    response.status_code = status_code
    response.json.return_value = json_data
    return response


@pytest.mark.django_db
def test_gitlab_data_sync_get_properties_and_rows(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    instance = GitlabDataSync.objects.create(
        table=table,
        gitlab_token="token",
        gitlab_project_id="42",
    )

    issues = [
        {
            "iid": 1,
            "title": "First issue",
            "state": "opened",
            "created_at": "2026-01-01T00:00:00Z",
            "web_url": "https://gitlab.com/baserow/baserow/-/issues/1",
            "description": "A description",
            "assignee": {"username": "alice"},
        },
    ]

    def fake_get(url, headers=None, timeout=None):
        assert headers["PRIVATE-TOKEN"] == "token"
        assert "/projects/42/issues" in url
        return _fake_response(issues)

    sync_type = data_sync_type_registry.get("gitlab")

    with patch(
        "baserow.contrib.database.data_sync.gitlab_data_sync_type.get_http_request_function",
        return_value=lambda method, url, headers=None, timeout=None: fake_get(url, headers=headers, timeout=timeout),
    ):
        properties = sync_type.get_properties(instance)
        rows = sync_type.get_all_rows(instance)

    assert [p.key for p in properties] == [
        "iid",
        "title",
        "state",
        "created_at",
        "web_url",
        "description",
        "assignee",
    ]
    assert isinstance(properties[0].to_baserow_field(), NumberField)
    assert properties[0].unique_primary is True
    assert isinstance(properties[1].to_baserow_field(), TextField)

    assert len(rows) == 1
    assert rows[0]["iid"] == 1
    assert rows[0]["title"] == "First issue"
    assert rows[0]["assignee"] == "alice"
