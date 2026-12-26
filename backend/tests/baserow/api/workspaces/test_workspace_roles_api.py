import pytest


@pytest.mark.django_db
def test_workspace_roles_api(api_client, data_fixture):
    admin, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=admin)
    auth = {"HTTP_AUTHORIZATION": f"JWT {token}"}
    roles_url = f"/api/workspaces/{workspace.id}/roles/"

    response = api_client.post(
        roles_url,
        {"name": "Editor", "permissions": ["database.table.read"]},
        format="json",
        **auth,
    )
    assert response.status_code == 200, response.content
    role = response.json()
    assert role["name"] == "Editor"
    assert role["permissions"] == ["database.table.read"]

    # The name must be unique per workspace.
    response = api_client.post(
        roles_url, {"name": "Editor", "permissions": []}, format="json", **auth
    )
    assert response.status_code == 400

    response = api_client.get(roles_url, **auth)
    assert response.status_code == 200
    assert len(response.json()) == 1

    role_url = f"{roles_url}{role['id']}/"
    response = api_client.patch(
        role_url, {"name": "Viewer"}, format="json", **auth
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Viewer"

    response = api_client.delete(role_url, **auth)
    assert response.status_code == 204


@pytest.mark.django_db
def test_workspace_roles_api_member_forbidden(api_client, data_fixture):
    admin = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=admin)
    member, token = data_fixture.create_user_and_token()
    data_fixture.create_user_workspace(
        user=member, workspace=workspace, permissions="MEMBER"
    )

    response = api_client.post(
        f"/api/workspaces/{workspace.id}/roles/",
        {"name": "Editor", "permissions": []},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_workspace_roles_api_rejects_unknown_permissions(api_client, data_fixture):
    admin, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=admin)
    auth = {"HTTP_AUTHORIZATION": f"JWT {token}"}
    roles_url = f"/api/workspaces/{workspace.id}/roles/"

    response = api_client.post(
        roles_url,
        {"name": "Editor", "permissions": ["database.table.read", "not.a.real.perm"]},
        format="json",
        **auth,
    )
    assert response.status_code == 400
    assert "not.a.real.perm" in str(response.json())

    response = api_client.post(
        roles_url,
        {"name": "Editor", "permissions": ["database.table.read"]},
        format="json",
        **auth,
    )
    assert response.status_code == 200, response.content
    role = response.json()

    role_url = f"{roles_url}{role['id']}/"
    response = api_client.patch(
        role_url, {"permissions": ["nope"]}, format="json", **auth
    )
    assert response.status_code == 400

    response = api_client.patch(
        role_url,
        {"permissions": ["database.table.read", "database.table.update_row"]},
        format="json",
        **auth,
    )
    assert response.status_code == 200, response.content
    assert response.json()["permissions"] == [
        "database.table.read",
        "database.table.update_row",
    ]


@pytest.mark.django_db
def test_workspace_role_assign_api(api_client, data_fixture):
    from baserow.core.models import WorkspaceUser
    from baserow.core.workspace_roles import WorkspaceRoleHandler

    admin, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=admin)
    member = data_fixture.create_user()
    data_fixture.create_user_workspace(
        user=member, workspace=workspace, permissions="MEMBER"
    )
    role = WorkspaceRoleHandler().create_role(admin, workspace, "Editor")

    response = api_client.post(
        f"/api/workspaces/{workspace.id}/roles/{role.id}/assign/",
        {"user_id": member.id},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 204, response.content
    assert WorkspaceUser.objects.get(workspace=workspace, user=member).role_id == role.id


@pytest.mark.django_db
def test_workspace_roles_api_rejects_invalid_permission_types(api_client, data_fixture):
    admin, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=admin)
    auth = {"HTTP_AUTHORIZATION": f"JWT {token}"}
    roles_url = f"/api/workspaces/{workspace.id}/roles/"

    for invalid in (123, True, {"a": 1}, [123], [None], ["database.table.read", 123]):
        response = api_client.post(
            roles_url,
            {"name": "Bad role", "permissions": invalid},
            format="json",
            **auth,
        )
        assert response.status_code == 400, (invalid, response.content)
        assert response.json()["error"] == "ERROR_REQUEST_BODY_VALIDATION"

    response = api_client.post(
        roles_url,
        {"name": "Editor", "permissions": ["database.table.read"]},
        format="json",
        **auth,
    )
    assert response.status_code == 200, response.content
    role = response.json()
    role_url = f"{roles_url}{role['id']}/"

    for invalid in (123, True, {"a": 1}, [123], [None], ["database.table.read", 123]):
        response = api_client.patch(
            role_url, {"permissions": invalid}, format="json", **auth
        )
        assert response.status_code == 400, (invalid, response.content)
        assert response.json()["error"] == "ERROR_REQUEST_BODY_VALIDATION"

    response = api_client.get(roles_url, **auth)
    assert response.json()[0]["permissions"] == ["database.table.read"]


@pytest.mark.django_db
def test_workspace_roles_api_duplicate_name_errors(api_client, data_fixture):
    admin, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=admin)
    auth = {"HTTP_AUTHORIZATION": f"JWT {token}"}
    roles_url = f"/api/workspaces/{workspace.id}/roles/"

    first = api_client.post(
        roles_url, {"name": "Editor", "permissions": []}, format="json", **auth
    ).json()
    second = api_client.post(
        roles_url, {"name": "Viewer", "permissions": []}, format="json", **auth
    ).json()

    response = api_client.post(
        roles_url, {"name": "Editor", "permissions": []}, format="json", **auth
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_REQUEST_BODY_VALIDATION"
    assert "name" in response.json()["detail"]

    response = api_client.patch(
        f"{roles_url}{second['id']}/", {"name": "Editor"}, format="json", **auth
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_REQUEST_BODY_VALIDATION"
    assert "name" in response.json()["detail"]

    response = api_client.patch(
        f"{roles_url}{second['id']}/", {"name": "Viewer 2"}, format="json", **auth
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Viewer 2"
    assert first["name"] == "Editor"
