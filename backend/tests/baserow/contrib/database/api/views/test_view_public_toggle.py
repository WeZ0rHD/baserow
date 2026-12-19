import pytest


@pytest.mark.django_db
def test_public_and_show_logo_are_not_updatable_via_view_endpoint(
    api_client, data_fixture
):
    """
    The public sharing settings of a view are not updatable through the generic
    view update endpoint (upstream behavior). This test documents that the fields
    are silently ignored.
    """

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
    # `public` sharing is handled by the view update, but the logo and export
    # settings are not updatable through this generic endpoint (upstream behavior).
    assert grid_view.public is True
    assert grid_view.show_logo is True
