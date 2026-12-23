from baserow.contrib.database.mcp import services
from baserow.contrib.database.mcp.table.schemas import (
    CreateDatabaseInput,
    CreateTableInput,
    DeleteTableInput,
    GetApplicationInput,
    GetDashboardInput,
    GetDatabaseInput,
    GetTableInput,
    GetTableSchemaInput,
    GetViewInput,
    GetWebhookInput,
    GetWorkspaceInput,
    ListApplicationsInput,
    ListDashboardsInput,
    ListDatabasesInput,
    ListRolesInput,
    ListTablesInput,
    ListViewsInput,
    ListWebhooksInput,
    ListWorkspaceUsersInput,
    SearchTablesInput,
    SearchWorkspaceUsersInput,
    UpdateTableInput,
)
from baserow.core.mcp.models import MCPEndpoint
from baserow.core.mcp.registries import MCPTool


class ListDatabasesMcpTool(MCPTool):
    """
    List all databases in the workspace.
    Use this to discover database IDs before listing tables.
    """

    type = "list_databases"
    input_schema = ListDatabasesInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListDatabasesInput) -> list[dict]:
        databases = services.list_databases(endpoint.user, endpoint.workspace)
        return [{"id": db.id, "name": db.name, "order": db.order} for db in databases]


class ListRolesMcpTool(MCPTool):
    """
    List the custom roles of the workspace with their permissions.
    """

    type = "list_roles"
    input_schema = ListRolesInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListRolesInput) -> list[dict]:
        return services.list_roles(endpoint.user, endpoint.workspace)


class CreateDatabaseMcpTool(MCPTool):
    """
    Create a new database in the workspace.
    Returns the new database ID and name.
    """

    type = "create_database"
    enabled = False
    input_schema = CreateDatabaseInput

    def _sync_call(self, endpoint: MCPEndpoint, args: CreateDatabaseInput) -> dict:
        db = services.create_database(endpoint.user, endpoint.workspace, args.name)
        return {"id": db.id, "name": db.name}


class ListTablesMcpTool(MCPTool):
    """
    List all tables in the workspace, optionally filtered by database.
    Use this to discover table IDs before calling get_table_schema.
    """

    type = "list_tables"
    input_schema = ListTablesInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListTablesInput) -> list[dict]:
        tables = services.list_tables(
            endpoint.user, endpoint.workspace, database_id=args.database_id
        )
        return [
            {
                "id": t.id,
                "name": t.name,
                "order": t.order,
                "database_id": t.database_id,
            }
            for t in tables
        ]


class CreateTableMcpTool(MCPTool):
    """
    Create a new table in a database, optionally with initial fields.
    Fields are created in dependency order (regular → link_row → lookup → formula).
    For link_row fields, the linked table must already exist.
    """

    type = "create_table"
    enabled = False
    input_schema = CreateTableInput

    def _sync_call(self, endpoint: MCPEndpoint, args: CreateTableInput) -> dict:
        return services.create_table(
            endpoint.user,
            endpoint.workspace,
            args.database_id,
            args.name,
            [f.model_dump() for f in args.fields] if args.fields else None,
        )


class UpdateTableMcpTool(MCPTool):
    """
    Rename an existing table.
    Call list_tables first to get the table ID.
    """

    type = "update_table"
    enabled = False
    input_schema = UpdateTableInput

    def _sync_call(self, endpoint: MCPEndpoint, args: UpdateTableInput) -> dict:
        return services.update_table(
            endpoint.user, endpoint.workspace, args.table_id, args.name
        )


class DeleteTableMcpTool(MCPTool):
    """
    Delete (trash) a table and all its rows.
    The table can be restored from trash afterwards.
    """

    type = "delete_table"
    enabled = False
    input_schema = DeleteTableInput

    def _sync_call(self, endpoint: MCPEndpoint, args: DeleteTableInput) -> str:
        services.delete_table(endpoint.user, endpoint.workspace, args.table_id)
        return "Table successfully deleted."


class GetTableSchemaMcpTool(MCPTool):
    """
    Get the field schema for one or more tables.
    Call this before create_rows or update_rows to learn the field
    names and types accepted by those tools.
    """

    type = "get_table_schema"
    input_schema = GetTableSchemaInput

    def _sync_call(
        self, endpoint: MCPEndpoint, args: GetTableSchemaInput
    ) -> list[dict]:
        return services.get_table_schema(
            endpoint.user, endpoint.workspace, args.table_ids
        )


class ListViewsMcpTool(MCPTool):
    """
    List the views of a table with their type and order.
    Use list_tables first to find table IDs.
    """

    type = "list_views"
    input_schema = ListViewsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListViewsInput) -> list:
        return services.list_views(endpoint.user, endpoint.workspace, args.table_id)


class ListWorkspaceUsersMcpTool(MCPTool):
    """
    List the members of the workspace with their name, email and permission level.
    """

    type = "list_workspace_users"
    input_schema = ListWorkspaceUsersInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListWorkspaceUsersInput) -> list:
        return services.list_workspace_users(endpoint.user, endpoint.workspace)


class GetDatabaseMcpTool(MCPTool):
    """
    Get a single database by ID with its name.
    Use list_databases first to find database IDs.
    """

    type = "get_database"
    input_schema = GetDatabaseInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetDatabaseInput) -> dict:
        database = services.get_database(
            endpoint.user, endpoint.workspace, args.database_id
        )
        return {"id": database.id, "name": database.name}


class GetWorkspaceMcpTool(MCPTool):
    """
    Get information about the current workspace (id, name, members count).
    """

    type = "get_workspace"
    input_schema = GetWorkspaceInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetWorkspaceInput) -> dict:
        return services.get_workspace(endpoint.user, endpoint.workspace)


class GetViewMcpTool(MCPTool):
    """
    Get a single view by ID with its type and its table.
    Use list_views first to find view IDs.
    """

    type = "get_view"
    input_schema = GetViewInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetViewInput) -> dict:
        return services.get_view(endpoint.user, endpoint.workspace, args.view_id)


class ListViewFiltersMcpTool(MCPTool):
    """
    List the filters of a view with their field and type.
    Use list_views first to find view IDs.
    """

    type = "list_view_filters"
    input_schema = GetViewInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetViewInput) -> list:
        return services.list_view_filters(
            endpoint.user, endpoint.workspace, args.view_id
        )


class ListViewSortingsMcpTool(MCPTool):
    """
    List the sortings of a view with their field, type and order.
    Use list_views first to find view IDs.
    """

    type = "list_view_sortings"
    input_schema = GetViewInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetViewInput) -> list:
        return services.list_view_sortings(
            endpoint.user, endpoint.workspace, args.view_id
        )


class GetTableMcpTool(MCPTool):
    """
    Get a single table by ID with its name and database.
    Use list_tables first to find table IDs.
    """

    type = "get_table"
    input_schema = GetTableInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetTableInput) -> dict:
        table = services.get_table(endpoint.user, endpoint.workspace, args.table_id)
        return {
            "id": table.id,
            "name": table.name,
            "database_id": table.database_id,
            "order": str(table.order),
        }


class SearchTablesMcpTool(MCPTool):
    """
    Search the tables of the workspace by name.
    """

    type = "search_tables"
    input_schema = SearchTablesInput

    def _sync_call(self, endpoint: MCPEndpoint, args: SearchTablesInput) -> list:
        return services.search_tables(endpoint.user, endpoint.workspace, args.search)


class ListApplicationsMcpTool(MCPTool):
    """
    List all applications of the workspace with their type.
    """

    type = "list_applications"
    input_schema = ListApplicationsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListApplicationsInput) -> list:
        return services.list_applications(endpoint.user, endpoint.workspace)


class ListWebhooksMcpTool(MCPTool):
    """
    List the webhooks of a table with their events.
    """

    type = "list_webhooks"
    input_schema = ListWebhooksInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListWebhooksInput) -> list:
        return services.list_webhooks(endpoint.user, endpoint.workspace, args.table_id)


class GetWebhookMcpTool(MCPTool):
    """
    Get a single webhook by ID with its events.
    Use list_webhooks first to find webhook IDs.
    """

    type = "get_webhook"
    input_schema = GetWebhookInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetWebhookInput) -> dict:
        return services.get_webhook(endpoint.user, endpoint.workspace, args.webhook_id)


class ListDashboardsMcpTool(MCPTool):
    """
    List the dashboards of the workspace.
    """

    type = "list_dashboards"
    input_schema = ListDashboardsInput

    def _sync_call(self, endpoint: MCPEndpoint, args: ListDashboardsInput) -> list:
        return services.list_dashboards(endpoint.user, endpoint.workspace)


class SearchWorkspaceUsersMcpTool(MCPTool):
    """
    Search the members of the workspace by name or email.
    """

    type = "search_workspace_users"
    input_schema = SearchWorkspaceUsersInput

    def _sync_call(
        self, endpoint: MCPEndpoint, args: SearchWorkspaceUsersInput
    ) -> list:
        return services.search_workspace_users(
            endpoint.user, endpoint.workspace, args.search
        )


class GetDashboardMcpTool(MCPTool):
    """
    Get a single dashboard by ID.
    Use list_dashboards first to find dashboard IDs.
    """

    type = "get_dashboard"
    input_schema = GetDashboardInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetDashboardInput) -> dict:
        return services.get_dashboard(
            endpoint.user, endpoint.workspace, args.dashboard_id
        )


class GetApplicationMcpTool(MCPTool):
    """
    Get a single application by ID with its type.
    Use list_applications first to find application IDs.
    """

    type = "get_application"
    input_schema = GetApplicationInput

    def _sync_call(self, endpoint: MCPEndpoint, args: GetApplicationInput) -> dict:
        return services.get_application(
            endpoint.user, endpoint.workspace, args.application_id
        )
