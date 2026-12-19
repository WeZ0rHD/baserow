import pytest

from baserow.contrib.database.fields.exceptions import IncompatibleField
from baserow.contrib.database.fields.handler import FieldHandler
from baserow.contrib.database.rows.handler import RowHandler
from baserow.contrib.database.views.handler import ViewHandler
from baserow.contrib.database.views.models import KanbanView, KanbanViewFieldOptions


@pytest.mark.django_db
def test_newly_created_kanban_view(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    data_fixture.create_text_field(table=table, primary=True)
    single_select = data_fixture.create_single_select_field(table=table)

    handler = ViewHandler()
    view = handler.create_view(
        user, table=table, type_name="kanban", single_select_field=single_select
    )

    assert isinstance(view, KanbanView)
    assert view.single_select_field_id == single_select.id

    # Field options are created lazily when they are needed.
    assert KanbanViewFieldOptions.objects.count() == 0


@pytest.mark.django_db
def test_kanban_view_single_select_field_deleted(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_single_select_field(table=table)
    view = ViewHandler().create_view(
        user, table=table, type_name="kanban", single_select_field=field
    )

    FieldHandler().delete_field(user=user, field=field)

    view.refresh_from_db()
    assert view.single_select_field_id is None


@pytest.mark.django_db
def test_kanban_view_incompatible_field(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_text_field(table=table)

    with pytest.raises(IncompatibleField):
        ViewHandler().create_view(
            user, table=table, type_name="kanban", single_select_field=field
        )


@pytest.mark.django_db
def test_kanban_view_rows_endpoint(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    primary = data_fixture.create_text_field(table=table, primary=True)
    single_select = data_fixture.create_single_select_field(table=table)
    option_a = data_fixture.create_select_option(
        field=single_select, value="A", order=0
    )
    option_b = data_fixture.create_select_option(
        field=single_select, value="B", order=1
    )

    RowHandler().create_rows(
        user,
        table,
        [
            {primary.db_column: "row1", single_select.db_column: option_a.id},
            {primary.db_column: "row2", single_select.db_column: option_b.id},
            {primary.db_column: "row3", single_select.db_column: None},
        ],
    )

    view = ViewHandler().create_view(
        user, table, "kanban", name="Board", single_select_field=single_select
    )

    response = api_client.get(
        f"/api/database/views/kanban/{view.id}/",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 3
    assert len(data["results"]) == 3

    response = api_client.get(
        f"/api/database/views/kanban/{view.id}/?count=true",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    assert response.json() == {"count": 3}

    response = api_client.get(
        f"/api/database/views/kanban/{view.id}/?include=field_options",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200
    data = response.json()
    assert set(data["field_options"].keys()) == {
        str(primary.id),
        str(single_select.id),
    }


@pytest.mark.django_db
def test_kanban_view_update_single_select_field_to_null(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_single_select_field(table=table)
    view = ViewHandler().create_view(
        user, table, "kanban", name="Board", single_select_field=field
    )

    response = api_client.patch(
        f"/api/database/views/{view.id}/",
        {"single_select_field": None},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    view.refresh_from_db()
    assert view.single_select_field_id is None
