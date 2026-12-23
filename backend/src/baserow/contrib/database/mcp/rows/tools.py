from baserow.contrib.database.mcp import services
from baserow.contrib.database.mcp.rows.schemas import (
    CreateRowCommentInput,
    CreateRowsInput,
    DeleteRowCommentInput,
    DeleteRowsInput,
    GetRowCommentInput,
    GetRowHistoryInput,
    GetRowInput,
    ListRowCommentsInput,
    ListRowsInput,
    SearchRowsInput,
    UpdateRowCommentInput,
    UpdateRowsInput,
)
from baserow.core.mcp.models import MCPEndpoint
from baserow.core.mcp.registries import MCPTool


class ListRowsMcpTool(MCPTool):
    """
    List rows from a table with optional search and pagination.
    Returns rows with user-facing field names as keys.
    """

    type = "list_table_rows"
    input_schema = ListRowsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListRowsInput) -> dict:
        return services.list_rows(
            endpoint.user,
            endpoint.workspace,
            args.table_id,
            search=args.search or "",
            page=args.page,
            size=args.size,
        )


class CreateRowsMcpTool(MCPTool):
    """
    Create one or more rows in a table.
    Call get_table_schema first to learn the field names and types.
    Use user-facing field names as keys, not internal field IDs.
    """

    type = "create_rows"
    input_schema = CreateRowsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: CreateRowsInput) -> list[dict]:
        return services.create_rows(
            endpoint.user, endpoint.workspace, args.table_id, args.rows
        )


class UpdateRowsMcpTool(MCPTool):
    """
    Update one or more existing rows in a table.
    Each row must include 'id' plus the fields to update.
    Call get_table_schema first to learn the field names.
    Use user-facing field names as keys, not internal field IDs.
    """

    type = "update_rows"
    input_schema = UpdateRowsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: UpdateRowsInput) -> list[dict]:
        return services.update_rows(
            endpoint.user,
            endpoint.workspace,
            args.table_id,
            [r.model_dump() for r in args.rows],
        )


class DeleteRowsMcpTool(MCPTool):
    """
    Delete one or more rows from a table by ID.
    Use list_table_rows to find row IDs first.
    """

    type = "delete_rows"
    input_schema = DeleteRowsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: DeleteRowsInput) -> str:
        services.delete_rows(
            endpoint.user, endpoint.workspace, args.table_id, args.row_ids
        )
        return "Rows successfully deleted."


class GetRowMcpTool(MCPTool):
    """
    Get a single row by ID from a table, with human readable field names.
    Use list_table_rows first to find row IDs.
    """

    type = "get_row"
    input_schema = GetRowInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetRowInput) -> dict:
        return services.get_row(
            endpoint.user, endpoint.workspace, args.table_id, args.row_id
        )


class SearchRowsMcpTool(MCPTool):
    """
    Search rows of a table across all fields, with pagination.
    Returns rows with user-facing field names as keys.
    """

    type = "search_rows"
    input_schema = SearchRowsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: SearchRowsInput) -> dict:
        return services.search_rows(
            endpoint.user,
            endpoint.workspace,
            args.table_id,
            args.search,
            page=args.page,
            size=args.size,
        )


class GetRowHistoryMcpTool(MCPTool):
    """
    Get the change history of a row.
    Use list_table_rows first to find row IDs.
    """

    type = "get_row_history"
    input_schema = GetRowHistoryInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetRowHistoryInput) -> list:
        return services.get_row_history(
            endpoint.user, endpoint.workspace, args.table_id, args.row_id
        )


class ListRowCommentsMcpTool(MCPTool):
    """
    List the comments of a row.
    Use list_table_rows first to find row IDs.
    """

    type = "list_row_comments"
    input_schema = ListRowCommentsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListRowCommentsInput) -> list:
        return services.list_row_comments(
            endpoint.user, endpoint.workspace, args.table_id, args.row_id
        )


class CreateRowCommentMcpTool(MCPTool):
    """
    Create a comment on a row.
    Use list_table_rows first to find row IDs.
    """

    type = "create_row_comment"
    input_schema = CreateRowCommentInput

    def _sync_call(self, endpoint: MCPEndpoint, args: CreateRowCommentInput) -> dict:
        return services.create_row_comment(
            endpoint.user, endpoint.workspace, args.table_id, args.row_id, args.message
        )


class DeleteRowCommentMcpTool(MCPTool):
    """
    Delete a row comment. Only its author can delete it.
    Use list_row_comments first to find comment IDs.
    """

    type = "delete_row_comment"
    input_schema = DeleteRowCommentInput

    def _sync_call(self, endpoint: MCPEndpoint, args: DeleteRowCommentInput) -> dict:
        return services.delete_row_comment(
            endpoint.user, endpoint.workspace, args.comment_id
        )


class UpdateRowCommentMcpTool(MCPTool):
    """
    Update a row comment. Only its author can update it.
    Use list_row_comments first to find comment IDs.
    """

    type = "update_row_comment"
    input_schema = UpdateRowCommentInput

    def _sync_call(self, endpoint: MCPEndpoint, args: UpdateRowCommentInput) -> dict:
        return services.update_row_comment(
            endpoint.user, endpoint.workspace, args.comment_id, args.message
        )


class GetRowCommentMcpTool(MCPTool):
    """
    Get a single row comment by ID.
    Use list_row_comments first to find comment IDs.
    """

    type = "get_row_comment"
    input_schema = GetRowCommentInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetRowCommentInput) -> dict:
        return services.get_row_comment(
            endpoint.user, endpoint.workspace, args.comment_id
        )
