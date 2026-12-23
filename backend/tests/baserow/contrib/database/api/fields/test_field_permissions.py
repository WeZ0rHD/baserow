from django.urls import reverse

import pytest
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
)

from baserow.contrib.database.fields.models import FieldPermission
from baserow.core.models import WorkspaceRole, WorkspaceUser


@pytest.mark.django_db
def test_list_and_set_field_permissions(api_client, data_fixture):
    user, jwt_token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_text_field(table=table)
    role = WorkspaceRole.objects.create(
        workspace=table.database.workspace, name="Limited"
    )

    url = reverse("api:database:fields:permissions", kwargs={"field_id": field.id})

    response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {jwt_token}")
    assert response.status_code == HTTP_200_OK
    assert response.json() == []

    response = api_client.put(
        url,
        {
            "permissions": [
                {"role_id": role.id, "can_read": False, "can_update": True}
            ]
        },
        format="json",
        HTTP_AUTHORIZATION=f"JWT {jwt_token}",
    )
    assert response.status_code == HTTP_200_OK
    assert response.json() == [
        {"role_id": role.id, "can_read": False, "can_update": True}
    ]
    assert FieldPermission.objects.filter(field=field, role=role).count() == 1


@pytest.mark.django_db
def test_non_admin_cannot_manage_field_permissions(api_client, data_fixture):
    user, jwt_token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_text_field(table=table)
    WorkspaceUser.objects.filter(
        workspace=table.database.workspace, user=user
    ).update(permissions="MEMBER")

    url = reverse("api:database:fields:permissions", kwargs={"field_id": field.id})
    response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {jwt_token}")
    assert response.status_code == HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_rows_restricted_by_field_permissions(api_client, data_fixture):
    user, jwt_token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    database = data_fixture.create_database_application(workspace=workspace)
    table = data_fixture.create_database_table(database=database)
    field = data_fixture.create_text_field(table=table)
    model = table.get_model()
    row = model.objects.create(**{f"field_{field.id}": "secret"})

    role = WorkspaceRole.objects.create(workspace=workspace, name="Limited")
    WorkspaceUser.objects.filter(workspace=workspace, user=user).update(
        role=role, permissions="MEMBER"
    )
    FieldPermission.objects.create(
        field=field, role=role, can_read=False, can_update=False
    )

    url = reverse("api:database:rows:list", kwargs={"table_id": table.id})

    # The field is hidden from the list response.
    response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {jwt_token}")
    assert response.status_code == HTTP_200_OK
    assert f"field_{field.id}" not in response.json()["results"][0]

    # Updating the field is rejected.
    batch_url = reverse("api:database:rows:batch", kwargs={"table_id": table.id})
    response = api_client.patch(
        batch_url,
        {"items": [{"id": row.id, f"field_{field.id}": "new value"}]},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {jwt_token}",
    )
    assert response.status_code == HTTP_403_FORBIDDEN
