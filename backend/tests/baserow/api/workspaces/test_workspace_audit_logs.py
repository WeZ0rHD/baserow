import pytest

from baserow.core.action.models import Action


@pytest.mark.django_db
def test_list_workspace_audit_logs(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    Action.objects.create(
        user=user, workspace=workspace, type="create_view", params={}, scope="test"
    )

    response = api_client.get(
        f"/api/workspaces/{workspace.id}/audit-logs/",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 200, response.content
    data = response.json()
    assert len(data) == 1
    assert data[0]["type"] == "create_view"
    assert data[0]["user"]["id"] == user.id


@pytest.mark.django_db
def test_list_workspace_audit_logs_permission_denied(api_client, data_fixture):
    admin = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=admin)
    member, member_token = data_fixture.create_user_and_token()
    data_fixture.create_user_workspace(
        user=member, workspace=workspace, permissions="MEMBER"
    )

    response = api_client.get(
        f"/api/workspaces/{workspace.id}/audit-logs/",
        HTTP_AUTHORIZATION=f"JWT {member_token}",
    )

    assert response.status_code == 403
