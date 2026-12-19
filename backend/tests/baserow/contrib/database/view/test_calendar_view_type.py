import pytest

from baserow.contrib.database.fields.exceptions import IncompatibleField
from baserow.contrib.database.fields.handler import FieldHandler
from baserow.contrib.database.rows.handler import RowHandler
from baserow.contrib.database.views.handler import ViewHandler
from baserow.contrib.database.views.models import (
    CalendarView,
    CalendarViewFieldOptions,
)


@pytest.mark.django_db
def test_newly_created_calendar_view(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    data_fixture.create_text_field(table=table, primary=True)
    date_field = data_fixture.create_date_field(table=table)

    handler = ViewHandler()
    view = handler.create_view(
        user, table=table, type_name="calendar", date_field=date_field
    )

    assert isinstance(view, CalendarView)
    assert view.date_field_id == date_field.id

    # Field options are created lazily when they are needed.
    assert CalendarViewFieldOptions.objects.count() == 0


@pytest.mark.django_db
def test_calendar_view_date_field_deleted(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_date_field(table=table)
    view = ViewHandler().create_view(
        user, table=table, type_name="calendar", date_field=field
    )

    FieldHandler().delete_field(user=user, field=field)

    view.refresh_from_db()
    assert view.date_field_id is None


@pytest.mark.django_db
def test_calendar_view_incompatible_field(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_text_field(table=table)

    with pytest.raises(IncompatibleField):
        ViewHandler().create_view(
            user, table=table, type_name="calendar", date_field=field
        )


@pytest.mark.django_db
def test_calendar_view_rows_endpoint(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    primary = data_fixture.create_text_field(table=table, primary=True)
    date_field = data_fixture.create_date_field(table=table)

    RowHandler().create_rows(
        user,
        table,
        [
            {primary.db_column: "row1", date_field.db_column: "2026-12-01"},
            {primary.db_column: "row2", date_field.db_column: "2026-12-15"},
        ],
    )

    view = ViewHandler().create_view(
        user, table, "calendar", name="Calendar", date_field=date_field
    )

    response = api_client.get(
        f"/api/database/views/calendar/{view.id}/",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 2
    assert len(data["results"]) == 2

    response = api_client.get(
        f"/api/database/views/calendar/{view.id}/?count=true",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    assert response.json() == {"count": 2}
