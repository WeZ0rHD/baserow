import pytest

from baserow.contrib.database.rows.handler import RowHandler


@pytest.mark.django_db
def test_data_scanner_detects_sensitive_data(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    text_field = data_fixture.create_text_field(table=table, primary=True)
    other_field = data_fixture.create_text_field(table=table)
    RowHandler().create_rows(
        user,
        table,
        [
            {text_field.db_column: "contact me at john@example.com"},
            {text_field.db_column: "nothing here"},
            {other_field.db_column: "IBAN FR7630006000011234567890189"},
        ],
    )

    response = api_client.post(
        f"/api/database/rows/table/{table.id}/data-scan/",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["scanned_rows"] == 3

    by_field = {
        finding["field_id"]: {entry["type"]: entry for entry in finding["types"]}
        for finding in data["fields"]
    }
    email = by_field[text_field.id]["email"]
    assert email["count"] == 1
    # The sensitive value itself must be masked.
    assert email["samples"][0] != "john@example.com"
    assert email["samples"][0].startswith("jo")
    assert "iban" in by_field[other_field.id]
