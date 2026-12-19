from typing import List, Optional

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import PermissionDenied

from baserow.core.models import Workspace, WorkspaceRole, WorkspaceUser


class WorkspaceRoleHandler:
    def _check_admin(self, user: AbstractUser, workspace: Workspace) -> None:
        """
        Only the admins of the workspace can manage its roles.

        :raises PermissionDenied: If the user is not an admin of the workspace.
        """

        is_admin = WorkspaceUser.objects.filter(
            workspace=workspace, user=user, permissions="ADMIN"
        ).exists()
        if not is_admin:
            raise PermissionDenied(
                "Only workspace admins can manage the workspace roles."
            )

    def list_roles(self, user: AbstractUser, workspace: Workspace):
        self._check_admin(user, workspace)
        return WorkspaceRole.objects.filter(workspace=workspace)

    def create_role(
        self,
        user: AbstractUser,
        workspace: Workspace,
        name: str,
        permissions: Optional[List[str]] = None,
    ) -> WorkspaceRole:
        self._check_admin(user, workspace)
        return WorkspaceRole.objects.create(
            workspace=workspace,
            name=name,
            permissions=permissions or [],
            created_by=user,
        )

    def update_role(
        self,
        user: AbstractUser,
        role: WorkspaceRole,
        name: Optional[str] = None,
        permissions: Optional[List[str]] = None,
    ) -> WorkspaceRole:
        self._check_admin(user, role.workspace)
        if name is not None:
            role.name = name
        if permissions is not None:
            role.permissions = permissions
        role.save()
        return role

    def delete_role(self, user: AbstractUser, role: WorkspaceRole) -> None:
        self._check_admin(user, role.workspace)
        role.delete()

    def assign_role(
        self,
        user: AbstractUser,
        workspace: Workspace,
        target_user_id: int,
        role: Optional[WorkspaceRole],
    ) -> WorkspaceUser:
        """
        Assigns (or removes when role is None) a custom role to a workspace member.

        :param user: The user performing the change, must be an admin.
        :param workspace: The workspace the role belongs to.
        :param target_user_id: The id of the member to assign the role to.
        :param role: The role to assign, or None to remove the current one.
        :raises PermissionDenied: If the user is not an admin of the workspace.
        :raises WorkspaceUser.DoesNotExist: If the member doesn't exist.
        :return: The updated workspace user.
        """

        self._check_admin(user, workspace)
        workspace_user = WorkspaceUser.objects.get(
            workspace=workspace, user_id=target_user_id
        )
        if role is not None and role.workspace_id != workspace.id:
            raise WorkspaceRole.DoesNotExist()
        workspace_user.role = role
        workspace_user.save()
        return workspace_user
