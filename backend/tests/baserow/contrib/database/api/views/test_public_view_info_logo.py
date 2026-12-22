import pytest

from baserow.core.models import WorkspaceBranding


@pytest.mark.django_db
def test_public_view_info_includes_workspace_logo(api_client, data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    data_fixture.create_text_field(table=table, primary=True)
    view = data_fixture.create_grid_view(table=table)
    view.public = True
    view.save()
    logo = data_fixture.create_user_file()
    WorkspaceBranding.objects.create(workspace=table.database.workspace, logo=logo)

    response = api_client.get(f"/api/database/views/{view.slug}/public/info/")

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["workspace_logo"]["name"] == logo.name
    assert data["workspace_logo"]["url"]
