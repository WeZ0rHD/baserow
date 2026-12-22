import pytest

from baserow.contrib.database.fields.handler import FieldHandler
from baserow.contrib.database.rows.ai_field_handler import AiFieldHandler
from baserow.contrib.database.rows.handler import RowHandler
from baserow.core.exceptions import UserNotInWorkspace


def _create_ai_field_and_rows(data_fixture):
    data_fixture.register_fake_generate_ai_type()
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    name_field = data_fixture.create_text_field(
        table=table, primary=True, name="Name"
    )
    ai_field = FieldHandler().create_field(
        user,
        table,
        "ai",
        name="Summary",
        ai_generative_ai_type="test_generative_ai",
        ai_generative_ai_model="test_1",
        ai_prompt=f"Summarize field_{name_field.id} in one sentence",
    )
    RowHandler().create_rows(
        user,
        table,
        [
            {name_field.db_column: "Hello world"},
            {name_field.db_column: "Second row"},
        ],
    )
    return user, token, table, ai_field


@pytest.mark.django_db
def test_generate_ai_field_values(data_fixture):
    user, _, table, ai_field = _create_ai_field_and_rows(data_fixture)

    updated, generated = AiFieldHandler().generate_values(user, ai_field, limit=1)
    assert updated == 1
    assert len(generated) == 1

    model = table.get_model()
    values = list(
        model.objects.order_by("id").values_list(ai_field.db_column, flat=True)
    )
    assert values[0].startswith("Generated with temperature")
    assert "Summarize Hello world in one sentence" in values[0]
    assert values[1] is None

    updated, generated = AiFieldHandler().generate_values(user, ai_field)
    assert updated == 2
    assert len(generated) == 2


@pytest.mark.django_db
def test_generate_ai_field_values_api(api_client, data_fixture):
    user, token, table, ai_field = _create_ai_field_and_rows(data_fixture)

    response = api_client.post(
        f"/api/database/fields/{ai_field.id}/generate/",
        {},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["updated"] == 2
    assert len(data["values"]) == 2


@pytest.mark.django_db
def test_generate_ai_field_values_permission_denied(data_fixture):
    _, _, _, ai_field = _create_ai_field_and_rows(data_fixture)
    other_user = data_fixture.create_user()

    with pytest.raises(UserNotInWorkspace):
        AiFieldHandler().generate_values(other_user, ai_field)

@pytest.mark.django_db
def test_generate_ai_field_choice_values(data_fixture):
    data_fixture.register_fake_generate_ai_type()
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    name_field = data_fixture.create_text_field(table=table, primary=True, name="Name")
    ai_field = FieldHandler().create_field(
        user,
        table,
        "ai",
        name="Categorize",
        ai_generative_ai_type="test_generative_ai",
        ai_generative_ai_model="test_1",
        ai_output_type="choice",
        ai_prompt=f"Categorize field_{name_field.id}",
        select_options=[
            {"id": 1, "value": "A", "color": "blue"},
            {"id": 2, "value": "B", "color": "red"},
        ],
    )
    RowHandler().create_rows(user, table, [{name_field.db_column: "hello"}])

    updated, values = AiFieldHandler().generate_values(user, ai_field)

    assert updated == 1
    # The fake AI model returns the first choice when a list is provided.
    assert list(values.values())[0] == "A"
