import pytest

from baserow.contrib.database.rows.handler import RowHandler
from baserow.contrib.database.rows.models import RowComment


@pytest.mark.django_db
def test_row_comment_crud(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)
    field = data_fixture.create_text_field(table=table)
    row = RowHandler().create_rows(user, table, [{field.db_column: "a"}]).created_rows[
        0
    ]

    url = f"/api/database/rows/table/{table.id}/{row.id}/comments/"

    response = api_client.post(
        url,
        {"message": "Hello"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    data = response.json()
    comment_id = data["id"]
    assert data["message"] == "Hello"
    assert data["row_id"] == row.id
    assert data["user"]["id"] == user.id

    response = api_client.get(url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 200
    assert len(response.json()) == 1

    item_url = f"{url}{comment_id}/"
    response = api_client.patch(
        item_url,
        {"message": "Edited"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    assert response.json()["message"] == "Edited"

    response = api_client.delete(item_url, HTTP_AUTHORIZATION=f"JWT {token}")
    assert response.status_code == 204
    assert RowComment.objects.count() == 0


@pytest.mark.django_db
def test_row_comment_mention_creates_notification(api_client, data_fixture):
    from baserow.core.notifications.models import NotificationRecipient

    user, token = data_fixture.create_user_and_token()
    mentioned_user = data_fixture.create_user()
    not_member_user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    data_fixture.create_user_workspace(
        user=mentioned_user, workspace=table.database.workspace
    )
    field = data_fixture.create_text_field(table=table)
    row = RowHandler().create_rows(user, table, [{field.db_column: "a"}]).created_rows[
        0
    ]

    response = api_client.post(
        f"/api/database/rows/table/{table.id}/{row.id}/comments/",
        {
            "message": "ping @Dev",
            "mentioned_user_ids": [mentioned_user.id, not_member_user.id],
        },
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content

    recipients = NotificationRecipient.objects.filter(
        notification__type="row_comment_mention"
    )
    assert recipients.filter(recipient=mentioned_user).exists()
    # A user who is not a member of the workspace must not be notified.
    assert not recipients.filter(recipient=not_member_user).exists()
    # The author is never notified for their own comment.
    assert not recipients.filter(recipient=user).exists()


@pytest.mark.django_db
def test_row_comment_mention_email(data_fixture):
    from baserow.core.emails import NotificationsSummaryEmail
    from baserow.core.notifications.models import Notification

    from baserow.contrib.database.rows.notification_types import (
        RowCommentMentionNotificationType,
    )

    user = data_fixture.create_user()
    mentioned_user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    data_fixture.create_user_workspace(
        user=mentioned_user, workspace=table.database.workspace
    )
    comment = RowComment.objects.create(
        table=table, row_id=1, user=user, message="Hello there"
    )

    RowCommentMentionNotificationType.create_notification(
        comment, [mentioned_user], user
    )

    notification = Notification.objects.get(
        notificationrecipient__recipient=mentioned_user,
        type="row_comment_mention",
    )
    email = NotificationsSummaryEmail(
        to=["test@example.com"],
        notifications=[notification],
        new_notifications_count=1,
    )
    rendered = email.get_context()["notifications"][0]

    assert rendered["title"] == f"{user.first_name} mentioned you in a comment."
    assert rendered["description"] == "Hello there"
    assert rendered["url"].endswith(
        f"/notification/{table.database.workspace_id}/{notification.id}"
    )


@pytest.mark.django_db
def test_row_comment_can_only_be_modified_by_author(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    other_user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    data_fixture.create_user_workspace(user=other_user, workspace=table.database.workspace)
    comment = RowComment.objects.create(
        table=table, row_id=1, user=other_user, message="written by other"
    )

    response = api_client.patch(
        f"/api/database/rows/table/{table.id}/1/comments/{comment.id}/",
        {"message": "hijack"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 403
    assert response.json()["error"] == "ERROR_ROW_COMMENT_NOT_OWNED"

    response = api_client.delete(
        f"/api/database/rows/table/{table.id}/1/comments/{comment.id}/",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 403
    assert comment.message == "written by other"


@pytest.mark.django_db
def test_row_comment_user_without_table_access(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    table = data_fixture.create_database_table(user=user)

    response = api_client.post(
        f"/api/database/rows/table/{table.id}/1/comments/",
        {"message": "Hello"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200

    # Another user without access to the workspace can't read the comments.
    other_user, other_token = data_fixture.create_user_and_token()
    response = api_client.get(
        f"/api/database/rows/table/{table.id}/1/comments/",
        HTTP_AUTHORIZATION=f"JWT {other_token}",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "ERROR_USER_NOT_IN_GROUP"
