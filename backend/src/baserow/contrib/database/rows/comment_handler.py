from typing import List, Optional

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser

from baserow.contrib.database.rows.exceptions import (
    RowCommentDoesNotExist,
    RowCommentNotOwned,
)
from baserow.contrib.database.rows.models import RowComment
from baserow.contrib.database.table.models import Table
from baserow.contrib.database.table.operations import (
    CreateRowDatabaseTableOperationType,
    ListRowsDatabaseTableOperationType,
)
from baserow.core.handler import CoreHandler


class RowCommentHandler:
    def _check_permission(self, user: AbstractUser, operation_type: str, table: Table):
        CoreHandler().check_permissions(
            user,
            operation_type,
            workspace=table.database.workspace,
            context=table,
        )

    def list_comments(
        self, user: AbstractUser, table: Table, row_id: int
    ):
        """
        Lists all the comments of the provided row the user has access to.

        :param user: The user on whose behalf the comments are listed.
        :param table: The table the row belongs to.
        :param row_id: The id of the row to list the comments from.
        :return: The queryset of comments of the row.
        """

        self._check_permission(
            user, ListRowsDatabaseTableOperationType.type, table
        )
        return RowComment.objects.filter(table=table, row_id=row_id).select_related(
            "user"
        )

    def get_comment(
        self, user: AbstractUser, table: Table, comment_id: int
    ) -> RowComment:
        """
        Returns a single row comment if it exists.

        :param user: The user on whose behalf the comment is fetched.
        :param table: The table the comment belongs to.
        :param comment_id: The id of the comment to fetch.
        :raises RowCommentDoesNotExist: If the comment doesn't exist.
        :return: The requested comment.
        """

        try:
            comment = RowComment.objects.select_related("user").get(
                pk=comment_id, table=table
            )
        except RowComment.DoesNotExist:
            raise RowCommentDoesNotExist(comment_id)

        self._check_permission(
            user, ListRowsDatabaseTableOperationType.type, table
        )
        return comment

    def create_comment(
        self,
        user: AbstractUser,
        table: Table,
        row_id: int,
        message: str,
        mentioned_user_ids: Optional[List[int]] = None,
    ) -> RowComment:
        """
        Creates a new comment on the provided row.

        :param user: The user creating the comment.
        :param table: The table the row belongs to.
        :param row_id: The id of the commented row.
        :param message: The content of the comment.
        :param mentioned_user_ids: The ids of the users mentioned in the comment.
        :return: The created comment.
        """

        self._check_permission(
            user, CreateRowDatabaseTableOperationType.type, table
        )
        comment = RowComment.objects.create(
            table=table, row_id=row_id, user=user, message=message
        )

        from baserow.contrib.database.rows.signals import row_comment_created

        row_comment_created.send(
            sender=self, user=user, table=table, row_id=row_id, comment=comment
        )

        if mentioned_user_ids:
            from .notification_types import RowCommentMentionNotificationType

            mentioned_users = list(
                get_user_model()
                .objects.filter(
                    id__in=mentioned_user_ids,
                    workspaceuser__workspace_id=table.database.workspace_id,
                )
                .exclude(id=user.id)
            )
            if mentioned_users:
                RowCommentMentionNotificationType.create_notification(
                    comment, mentioned_users, user
                )

        return comment

    def update_comment(
        self, user: AbstractUser, comment: RowComment, message: str
    ) -> RowComment:
        """
        Updates the message of an existing comment. Only its author can update it.

        :param user: The user updating the comment.
        :param comment: The comment to update.
        :param message: The new content of the comment.
        :raises RowCommentNotOwned: If the user didn't write the comment.
        :return: The updated comment.
        """

        if comment.user_id != user.id:
            raise RowCommentNotOwned()
        comment.message = message
        comment.save()
        return comment

    def delete_comment(self, user: AbstractUser, comment: RowComment) -> None:
        """
        Deletes an existing comment. Only its author can delete it.

        :param user: The user deleting the comment.
        :param comment: The comment to delete.
        :raises RowCommentNotOwned: If the user didn't write the comment.
        """

        if comment.user_id != user.id:
            raise RowCommentNotOwned()
        comment.delete()
