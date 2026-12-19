import pytest

from baserow.contrib.database.views.exceptions import ViewDoesNotExist
from baserow.contrib.database.views.handler import ViewHandler


@pytest.mark.django_db
def test_personal_view_is_only_visible_to_its_owner(data_fixture):
    owner = data_fixture.create_user()
    other_user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=owner)
    data_fixture.create_user_workspace(
        user=other_user, workspace=table.database.workspace
    )

    handler = ViewHandler()
    personal_view = handler.create_view(
        owner, table, "grid", name="Private", ownership_type="personal"
    )
    shared_view = handler.create_view(owner, table, "grid", name="Shared")

    owner_views = {view.id for view in handler.list_views(owner, table)}
    other_views = {view.id for view in handler.list_views(other_user, table)}

    assert personal_view.id in owner_views
    assert shared_view.id in owner_views
    assert personal_view.id not in other_views
    assert shared_view.id in other_views

    # The other user can access the collaborative view directly.
    assert handler.get_view_as_user(other_user, shared_view.id).id == shared_view.id

    # But not the personal one, which must look like it doesn't exist.
    with pytest.raises(ViewDoesNotExist):
        handler.get_view_as_user(other_user, personal_view.id)

    # Its owner can still access it.
    assert handler.get_view_as_user(owner, personal_view.id).id == personal_view.id
