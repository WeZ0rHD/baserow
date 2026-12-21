import pytest

from baserow.core.models import WorkspaceBranding


@pytest.mark.django_db
def test_workspace_branding_api(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    logo = data_fixture.create_user_file(uploaded_by=user)
    auth = {"HTTP_AUTHORIZATION": f"JWT {token}"}
    url = f"/api/workspaces/{workspace.id}/branding/"

    response = api_client.get(url, **auth)
    assert response.status_code == 200, response.content
    assert response.json() == {"logo": None}

    response = api_client.patch(
        url, {"logo_file_id": logo.id}, format="json", **auth
    )
    assert response.status_code == 200, response.content
    data = response.json()
    assert data["logo"]["id"] == logo.id
    assert data["logo"]["name"] == logo.name
    assert data["logo"]["url"]

    branding = WorkspaceBranding.objects.get(workspace=workspace)
    assert branding.logo_id == logo.id

    # The logo can also be set by file name (what the upload endpoint returns).
    response = api_client.patch(
        url, {"logo_file_name": logo.name}, format="json", **auth
    )
    assert response.status_code == 200, response.content
    assert response.json()["logo"]["id"] == logo.id

    response = api_client.patch(url, {"logo_file_id": None}, format="json", **auth)
    assert response.status_code == 200
    assert response.json() == {"logo": None}
    branding.refresh_from_db()
    assert branding.logo_id is None


@pytest.mark.django_db
def test_workspace_branding_api_requires_admin(api_client, data_fixture):
    admin = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=admin)
    member, member_token = data_fixture.create_user_and_token()
    data_fixture.create_user_workspace(
        user=member, workspace=workspace, permissions="MEMBER"
    )

    response = api_client.get(
        f"/api/workspaces/{workspace.id}/branding/",
        HTTP_AUTHORIZATION=f"JWT {member_token}",
    )

    assert response.status_code == 403
