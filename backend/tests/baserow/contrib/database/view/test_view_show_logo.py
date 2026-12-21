import pytest

from baserow.contrib.database.views.handler import ViewHandler
from baserow.core.exceptions import UserNotInWorkspace


@pytest.mark.django_db
def test_set_show_logo(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    view = data_fixture.create_grid_view(table=table)

    ViewHandler().set_show_logo(user, view, False)

    view.refresh_from_db()
    assert view.show_logo is False


@pytest.mark.django_db
def test_set_show_logo_requires_workspace_access(data_fixture):
    user = data_fixture.create_user()
    other_user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    view = data_fixture.create_grid_view(table=table)

    with pytest.raises(UserNotInWorkspace):
        ViewHandler().set_show_logo(other_user, view, False)
