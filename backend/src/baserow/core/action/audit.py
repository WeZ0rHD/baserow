from typing import Optional

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet

from baserow.core.action.models import Action
from baserow.core.models import Workspace, WorkspaceUser


class AuditLogHandler:
    def list_actions(
        self,
        user: AbstractUser,
        workspace: Workspace,
        limit: int = 50,
        offset: int = 0,
        action_type: Optional[str] = None,
    ) -> QuerySet:
        """
        Lists the actions performed in the provided workspace. Only the admins of
        the workspace can access the audit logs.

        :param user: The user requesting the audit logs.
        :param workspace: The workspace to list the actions for.
        :param limit: The maximum number of actions to return.
        :param offset: The offset of the first action to return.
        :param action_type: Optionally filter on a specific action type.
        :raises PermissionDenied: If the user is not an admin of the workspace.
        :return: The queryset of actions.
        """

        workspace_user = WorkspaceUser.objects.filter(
            workspace=workspace, user=user
        ).first()
        if workspace_user is None or workspace_user.permissions != "ADMIN":
            raise PermissionDenied(
                "Only workspace admins can access the audit logs."
            )

        queryset = Action.objects.filter(workspace=workspace).select_related("user")
        if action_type:
            queryset = queryset.filter(type=action_type)

        return queryset.order_by("-created_on", "-id")[offset : offset + limit]
