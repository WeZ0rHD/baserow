import pytest

from baserow.contrib.database.rows.webhook_event_types import (
    RowsEnteredViewEventType,
)
from baserow.contrib.database.webhooks.exceptions import SkipWebhookCall
from baserow.contrib.database.webhooks.registries import webhook_event_type_registry


@pytest.mark.django_db()
def test_rows_entered_view_event_type(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_text_field(table=table, primary=True, name="Test 1")
    model = table.get_model()
    row = model.objects.create()
    view = data_fixture.create_grid_view(table=table)
    data_fixture.create_view_filter(
        view=view, field=field, type="contains", value="match"
    )
    webhook = data_fixture.create_table_webhook(
        table=table,
        request_method="POST",
        url="http://localhost",
        use_user_field_names=False,
    )
    event = webhook.events.create(event_type="rows.entered_view")
    event.views.add(view)

    event_type = webhook_event_type_registry.get("rows.entered_view")
    assert isinstance(event_type, RowsEnteredViewEventType)

    # The row does not match the view filter, so the webhook must be skipped.
    with pytest.raises(SkipWebhookCall):
        event_type.get_payload(
            event_id="1", webhook=webhook, model=model, table=table, rows=[row]
        )

    # Once the row matches the view filter, it is included in the payload.
    model.objects.filter(id=row.id).update(**{field.db_column: "match"})
    row.refresh_from_db()

    payload = event_type.get_payload(
        event_id="1", webhook=webhook, model=model, table=table, rows=[row]
    )

    assert payload["event_type"] == "rows.entered_view"
    assert payload["table_id"] == table.id
    assert payload["views"] == [
        {
            "id": view.id,
            "name": view.name,
            "items": [
                {
                    "id": row.id,
                    "order": str(row.order),
                    f"field_{field.id}": "match",
                }
            ],
        }
    ]
