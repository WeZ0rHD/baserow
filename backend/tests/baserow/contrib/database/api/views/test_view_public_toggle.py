import pytest


@pytest.mark.django_db
def test_patch_view_public_and_show_logo(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    grid_view = data_fixture.create_grid_view(table=table)

    response = api_client.patch(
        f"/api/database/views/{grid_view.id}/",
        {"public": True, "show_logo": False},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 200, response.content
    grid_view.refresh_from_db()
    assert grid_view.public is True
    assert grid_view.show_logo is False
