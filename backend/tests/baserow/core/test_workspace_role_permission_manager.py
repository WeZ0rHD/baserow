import pytest

from baserow.core.handler import CoreHandler
from baserow.core.operations import UpdateWorkspaceOperationType
from baserow.core.workspace_roles import WorkspaceRoleHandler


@pytest.mark.django_db
def test_workspace_role_permission_manager(data_fixture):
    admin = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=admin)
    member = data_fixture.create_user()
    data_fixture.create_user_workspace(
        user=member, workspace=workspace, permissions="MEMBER"
    )

    def can_update_workspace():
        return bool(
            CoreHandler().check_permissions(
                member,
                UpdateWorkspaceOperationType.type,
                workspace=workspace,
                context=workspace,
                raise_permission_exceptions=False,
            )
        )

    # A plain member can't update the workspace.
    assert can_update_workspace() is False

    # Once a custom role granting the operation is assigned, they can.
    role = WorkspaceRoleHandler().create_role(
        admin,
        workspace,
        "Renamer",
        permissions=[UpdateWorkspaceOperationType.type],
    )
    WorkspaceRoleHandler().assign_role(admin, workspace, member.id, role)

    assert can_update_workspace() is True
