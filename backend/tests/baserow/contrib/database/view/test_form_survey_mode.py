import pytest

from baserow.contrib.database.views.handler import ViewHandler
from baserow.contrib.database.views.registries import form_view_mode_registry


def test_survey_mode_registered():
    assert "survey" in form_view_mode_registry.get_types()
    assert "survey" in [choice[0] for choice in form_view_mode_registry.get_choices()]


@pytest.mark.django_db
def test_create_form_view_with_survey_mode(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)

    view = ViewHandler().create_view(
        user, table, "form", name="Survey", mode="survey"
    )

    assert view.mode == "survey"
