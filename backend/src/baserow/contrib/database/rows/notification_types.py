from dataclasses import asdict, dataclass
from typing import List

from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext as _

from baserow.contrib.database.rows.models import RowComment
from baserow.core.notifications.handler import NotificationHandler
from baserow.core.notifications.registries import (
    EmailNotificationTypeMixin,
    NotificationType,
)


@dataclass
class RowCommentMentionNotificationData:
    comment_id: int
    table_id: int
    row_id: int
    database_id: int
    workspace_id: int
    message: str
    mentioned_by: str


class RowCommentMentionNotificationType(
    EmailNotificationTypeMixin, NotificationType
):
    type = "row_comment_mention"
    has_web_frontend_route = True

    @classmethod
    def create_notification(
        cls,
        comment: RowComment,
        mentioned_users: List[AbstractUser],
        sender: AbstractUser,
    ):
        """
        Creates a notification for each mentioned user in the comment.

        :param comment: The comment where the users have been mentioned.
        :param mentioned_users: The users that have been mentioned.
        :param sender: The user who wrote the comment.
        """

        NotificationHandler.create_direct_notification_for_users(
            notification_type=cls.type,
            recipients=mentioned_users,
            sender=sender,
            workspace=comment.table.database.workspace,
            data=asdict(
                RowCommentMentionNotificationData(
                    comment_id=comment.id,
                    table_id=comment.table_id,
                    row_id=comment.row_id,
                    database_id=comment.table.database_id,
                    workspace_id=comment.table.database.workspace_id,
                    message=comment.message[:255],
                    mentioned_by=sender.first_name,
                )
            ),
        )

    @classmethod
    def get_notification_title_for_email(cls, notification, context):
        sender = notification.sender
        return _("%(user)s mentioned you in a comment.") % {
            "user": sender.first_name if sender else _("A user"),
        }

    @classmethod
    def get_notification_description_for_email(cls, notification, context):
        return notification.data.get("message", None)
