import pytest

from baserow.core.models import WorkspaceSSOConfiguration


@pytest.mark.django_db
def test_workspace_sso_settings_api(api_client, data_fixture):
    admin, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=admin)
    auth = {"HTTP_AUTHORIZATION": f"JWT {token}"}
    url = f"/api/workspaces/{workspace.id}/sso/"

    response = api_client.get(url, **auth)
    assert response.status_code == 200, response.content
    assert response.json()["enabled"] is False

    response = api_client.patch(
        url,
        {
            "enabled": True,
            "client_id": "client",
            "client_secret": "secret",
            "authorization_endpoint": "https://idp.example.com/authorize",
        },
        format="json",
        **auth,
    )
    assert response.status_code == 200, response.content
    data = response.json()
    assert data["enabled"] is True
    assert data["client_id"] == "client"
    # The client secret is never returned.
    assert "client_secret" not in data

    configuration = WorkspaceSSOConfiguration.objects.get(workspace=workspace)
    assert configuration.client_secret == "secret"

    # An empty secret keeps the existing one.
    response = api_client.patch(
        url, {"client_secret": ""}, format="json", **auth
    )
    assert response.status_code == 200
    configuration.refresh_from_db()
    assert configuration.client_secret == "secret"


@pytest.mark.django_db
def test_workspace_sso_settings_api_requires_admin(api_client, data_fixture):
    admin = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=admin)
    member, member_token = data_fixture.create_user_and_token()
    data_fixture.create_user_workspace(
        user=member, workspace=workspace, permissions="MEMBER"
    )

    response = api_client.get(
        f"/api/workspaces/{workspace.id}/sso/",
        HTTP_AUTHORIZATION=f"JWT {member_token}",
    )

    assert response.status_code == 403
