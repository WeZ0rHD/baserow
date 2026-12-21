import pytest


@pytest.mark.django_db
def test_update_view_show_logo(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    view = data_fixture.create_grid_view(table=table)

    response = api_client.patch(
        f"/api/database/views/{view.id}/show-logo/",
        {"show_logo": False},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 200, response.content
    assert response.json() == {"show_logo": False}
    view.refresh_from_db()
    assert view.show_logo is False
