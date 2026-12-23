from typing import Dict, List

from django.contrib.auth.models import AbstractUser

from baserow.contrib.database.fields.models import Field, FieldPermission
from baserow.contrib.database.table.models import Table
from baserow.core.handler import CoreHandler
from baserow.core.models import (
    WORKSPACE_USER_PERMISSION_ADMIN,
    WorkspaceRole,
    WorkspaceUser,
)
from baserow.core.operations import UpdateWorkspaceOperationType


class FieldPermissionHandler:
    def _check_admin(self, user: AbstractUser, table: Table):
        workspace = table.database.workspace
        CoreHandler().check_permissions(
            user,
            UpdateWorkspaceOperationType.type,
            workspace=workspace,
            context=workspace,
        )

    def get_field_permissions(
        self, user: AbstractUser, field: Field
    ) -> List[FieldPermission]:
        """
        Returns the field permissions configured for the provided field.
        """

        self._check_admin(user, field.table)
        return list(
            FieldPermission.objects.filter(field=field).select_related("role")
        )

    def set_field_permissions(
        self, user: AbstractUser, field: Field, permissions: List[Dict]
    ) -> List[FieldPermission]:
        """
        Replaces the field permissions of the provided field.

        :param permissions: A list of dicts with `role_id`, `can_read` and
            `can_update` keys.
        """

        self._check_admin(user, field.table)

        workspace = field.table.database.workspace
        role_ids = [p["role_id"] for p in permissions]
        valid_role_ids = set(
            WorkspaceRole.objects.filter(
                workspace=workspace, id__in=role_ids
            ).values_list("id", flat=True)
        )
        if valid_role_ids != set(role_ids):
            raise WorkspaceRole.DoesNotExist(
                "One of the roles doesn't belong to this workspace."
            )

        from django.db import transaction

        with transaction.atomic():
            FieldPermission.objects.filter(field=field).delete()
            return [
                FieldPermission.objects.create(
                    field=field,
                    role_id=p["role_id"],
                    can_read=p.get("can_read", True),
                    can_update=p.get("can_update", True),
                )
                for p in permissions
            ]
    def get_restricted_field_ids(
        self, user: AbstractUser, table: Table, access: str = "read"
    ) -> set:
        """
        Returns the ids of the fields the user can't read or update because of
        their role permissions.

        :param access: Either `read` or `update`.
        """

        workspace_user = WorkspaceUser.objects.filter(
            workspace=table.database.workspace, user=user
        ).first()
        if (
            workspace_user is None
            or workspace_user.role_id is None
            or workspace_user.permissions == WORKSPACE_USER_PERMISSION_ADMIN
        ):
            return set()

        permissions = FieldPermission.objects.filter(
            field__table=table, role_id=workspace_user.role_id
        )
        if access == "read":
            permissions = permissions.filter(can_read=False)
        else:
            permissions = permissions.filter(can_update=False)
        return set(permissions.values_list("field_id", flat=True))
