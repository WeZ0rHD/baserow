import pytest
from django.core.exceptions import PermissionDenied

from baserow.core.models import WorkspaceRole
from baserow.core.workspace_roles import WorkspaceRoleHandler


@pytest.mark.django_db
def test_workspace_role_crud(data_fixture):
    admin = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=admin)
    handler = WorkspaceRoleHandler()

    role = handler.create_role(
        admin, workspace, "Editor", permissions=["database.table.read"]
    )
    assert role.created_by_id == admin.id
    assert role.permissions == ["database.table.read"]

    assert list(handler.list_roles(admin, workspace)) == [role]

    handler.update_role(admin, role, name="Viewer", permissions=[])
    role.refresh_from_db()
    assert role.name == "Viewer"
    assert role.permissions == []

    handler.delete_role(admin, role)
    assert WorkspaceRole.objects.count() == 0


@pytest.mark.django_db
def test_workspace_role_requires_admin(data_fixture):
    admin = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=admin)
    member = data_fixture.create_user()
    data_fixture.create_user_workspace(
        user=member, workspace=workspace, permissions="MEMBER"
    )
    handler = WorkspaceRoleHandler()

    with pytest.raises(PermissionDenied):
        handler.create_role(member, workspace, "Editor")

    role = handler.create_role(admin, workspace, "Editor")
    with pytest.raises(PermissionDenied):
        handler.delete_role(member, role)


@pytest.mark.django_db
def test_workspace_role_assignment(data_fixture):
    admin = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=admin)
    member = data_fixture.create_user()
    data_fixture.create_user_workspace(
        user=member, workspace=workspace, permissions="MEMBER"
    )
    handler = WorkspaceRoleHandler()
    role = handler.create_role(
        admin, workspace, "Editor", permissions=["database.table.read"]
    )

    workspace_user = handler.assign_role(admin, workspace, member.id, role)
    assert workspace_user.role_id == role.id

    workspace_user = handler.assign_role(admin, workspace, member.id, None)
    assert workspace_user.role_id is None

    other_workspace = data_fixture.create_workspace(user=admin)
    other_role = handler.create_role(admin, other_workspace, "Other")
    with pytest.raises(Exception):
        handler.assign_role(admin, workspace, member.id, other_role)
