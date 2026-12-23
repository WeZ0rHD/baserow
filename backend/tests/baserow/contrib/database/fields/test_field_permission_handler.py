import pytest

from baserow.contrib.database.fields.field_permission_handler import (
    FieldPermissionHandler,
)
from baserow.contrib.database.fields.models import FieldPermission
from baserow.core.models import WorkspaceRole, WorkspaceUser


@pytest.mark.django_db
def test_get_restricted_field_ids(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=database)
    field = data_fixture.create_text_field(table=table)

    handler = FieldPermissionHandler()

    # No role assigned: no restriction.
    assert handler.get_restricted_field_ids(user, table, "read") == set()

    role = WorkspaceRole.objects.create(workspace=workspace, name="Limited")
    WorkspaceUser.objects.filter(workspace=workspace, user=user).update(
        role=role, permissions="MEMBER"
    )
    FieldPermission.objects.create(
        field=field, role=role, can_read=False, can_update=True
    )

    assert handler.get_restricted_field_ids(user, table, "read") == {field.id}
    assert handler.get_restricted_field_ids(user, table, "update") == set()

    FieldPermission.objects.filter(field=field).update(can_read=True, can_update=False)
    assert handler.get_restricted_field_ids(user, table, "read") == set()
    assert handler.get_restricted_field_ids(user, table, "update") == {field.id}


@pytest.mark.django_db
def test_admin_is_never_restricted(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=database)
    field = data_fixture.create_text_field(table=table)

    role = WorkspaceRole.objects.create(workspace=workspace, name="Limited")
    WorkspaceUser.objects.filter(workspace=workspace, user=user).update(role=role)
    FieldPermission.objects.create(
        field=field, role=role, can_read=False, can_update=False
    )

    handler = FieldPermissionHandler()
    assert handler.get_restricted_field_ids(user, table, "read") == set()
    assert handler.get_restricted_field_ids(user, table, "update") == set()


@pytest.mark.django_db
def test_set_field_permissions(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=database)
    field = data_fixture.create_text_field(table=table)
    role = WorkspaceRole.objects.create(workspace=workspace, name="Limited")

    handler = FieldPermissionHandler()
    permissions = handler.set_field_permissions(
        user, field, [{"role_id": role.id, "can_read": False, "can_update": True}]
    )

    assert len(permissions) == 1
    assert permissions[0].role_id == role.id
    assert permissions[0].can_read is False
    assert handler.get_field_permissions(user, field)[0].role_id == role.id

    # Replacing with an empty list removes all permissions.
    handler.set_field_permissions(user, field, [])
    assert handler.get_field_permissions(user, field) == []
