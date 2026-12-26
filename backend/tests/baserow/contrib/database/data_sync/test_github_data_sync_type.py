from unittest.mock import MagicMock, patch

import pytest

from baserow.contrib.database.data_sync.models import GithubDataSync
from baserow.contrib.database.data_sync.registries import data_sync_type_registry
from baserow.contrib.database.fields.models import NumberField, TextField


def _fake_response(json_data, status_code=200):
    response = MagicMock()
    response.ok = status_code < 400
    response.status_code = status_code
    response.json.return_value = json_data
    return response


@pytest.mark.django_db
def test_github_data_sync_get_properties_and_rows(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    instance = GithubDataSync.objects.create(
        table=table,
        github_token="token",
        github_repository="baserow/baserow",
    )

    issues = [
        {
            "number": 1,
            "title": "First issue",
            "state": "open",
            "created_at": "2026-01-01T00:00:00Z",
            "html_url": "https://github.com/baserow/baserow/issues/1",
            "body": "A body",
            "assignee": {"login": "alice"},
        },
        {
            "number": 2,
            "title": "A pull request",
            "pull_request": {"url": "https://api.github.com/..."},
        },
    ]

    def fake_get(url, headers=None, timeout=None):
        assert headers["Authorization"] == "Bearer token"
        assert "/repos/baserow/baserow/issues" in url
        return _fake_response(issues)

    sync_type = data_sync_type_registry.get("github")

    with patch(
        "baserow.contrib.database.data_sync.github_data_sync_type.get_http_request_function",
        return_value=lambda method, url, headers=None, timeout=None: fake_get(url, headers=headers, timeout=timeout),
    ):
        properties = sync_type.get_properties(instance)
        rows = sync_type.get_all_rows(instance)

    assert [p.key for p in properties] == [
        "number",
        "title",
        "state",
        "created_at",
        "html_url",
        "body",
        "assignee",
    ]
    assert isinstance(properties[0].to_baserow_field(), NumberField)
    assert properties[0].unique_primary is True
    assert isinstance(properties[1].to_baserow_field(), TextField)

    # Pull requests are excluded.
    assert len(rows) == 1
    assert rows[0]["number"] == 1
    assert rows[0]["title"] == "First issue"
    assert rows[0]["assignee"] == "alice"
