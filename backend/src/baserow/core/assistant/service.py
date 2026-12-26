import json
import logging
import re
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, Iterable, List, Optional, Tuple

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

import requests

from baserow.core.assistant.observability import record_usage
from baserow.core.exceptions import UserNotInWorkspace
from baserow.core.models import (
    AssistantChat,
    AssistantChatMessage,
    AssistantChunk,
    AssistantToolCall,
    Workspace,
    WorkspaceUser,
)

logger = logging.getLogger(__name__)


class KumaError(Exception):
    """Base error raised by the Kuma assistant."""


class KumaConfigurationError(KumaError):
    """Raised when no model is available or a provider is not configured."""


class KumaUnavailableError(KumaError):
    """Raised when the model provider cannot be reached."""


class KumaProviderError(KumaError):
    """Raised when a provider returns an invalid or error response."""


class KumaToolsUnsupportedError(KumaProviderError):
    """Raised when the selected model does not support tool calling."""


class KumaChatNotFound(KumaError):
    """Raised when a chat does not exist for the user and workspace."""


class KumaEmptyMessage(KumaError):
    """Raised when trying to send an empty message."""


class KumaCancelledError(KumaError):
    """Raised when the user cancelled the current assistant answer."""


class KumaActionError(KumaError):
    """Raised when a write action cannot be executed or undone."""


class KumaToolCallNotFound(KumaError):
    """Raised when a tool call / action does not exist for the chat."""


@dataclass
class KumaToolDeps:
    user: Any
    workspace: Any
    chat: Any
    service: "KumaService"
    tool_call_ids: list = field(default_factory=list)

    def run_tool(self, name: str, arguments: dict) -> str:
        result, _ = self.service.run_tool_call(
            self.user,
            self.workspace,
            self.chat,
            name,
            arguments,
            tool_call_ids=self.tool_call_ids,
        )
        return json.dumps(result, ensure_ascii=False, default=str)[
            : self.service.MAX_TOOL_RESULT_CHARS
        ]


class KumaService:
    """
    Assistant chat service backed by local Ollama and the configured cloud
    generative AI providers.

    Ollama settings are read from the workspace generative AI settings first
    (`ollama.host` and `ollama.models`), then from the environment variables
    `BASEROW_OLLAMA_HOST` and `BASEROW_OLLAMA_MODELS`. When no host is
    configured the local default `http://127.0.0.1:11434` is used.
    """

    DEFAULT_OLLAMA_HOST = "http://127.0.0.1:11434"
    MAX_HISTORY_MESSAGES = 40
    MAX_TOOL_RESULT_CHARS = 12000
    MAX_TOOL_ROUNDS = 4
    MAX_WRITE_ROWS = 50
    MAX_FAILED_ANSWER_ROWS = 50
    MAX_RAG_TABLES = 30
    MAX_RAG_ROWS_PER_TABLE = 200
    RAG_EMBED_BATCH_SIZE = 16
    RAG_INDEX_TTL_SECONDS = 300
    EMBEDDING_DIMENSIONS = 768
    TITLE_MAX_LENGTH = 80
    KNOWN_PROVIDERS = ("ollama", "openai", "anthropic", "mistral", "openrouter")
    CLOUD_PROVIDERS = ("openai", "anthropic", "mistral", "openrouter")
    CONFIRMATION_TOOLS = (
        "create_rows",
        "update_rows",
        "create_fields",
        "create_view",
        "create_dashboard",
        "create_database_schema",
    )
    SUPPORTED_VIEW_TYPES = (
        "grid",
        "gallery",
        "form",
        "kanban",
        "calendar",
        "timeline",
    )
    MAX_SCHEMA_TABLES = 20
    MAX_SCHEMA_FIELDS_PER_TABLE = 80
    LANGUAGE_NAMES = {
        "cs": "Czech",
        "de": "German",
        "en": "English",
        "es": "Spanish",
        "fa": "Persian",
        "fi": "Finnish",
        "fr": "French",
        "hu": "Hungarian",
        "id": "Indonesian",
        "it": "Italian",
        "ja": "Japanese",
        "ko": "Korean",
        "nl": "Dutch",
        "pl": "Polish",
        "pt": "Portuguese",
        "ru": "Russian",
        "tr": "Turkish",
        "uk": "Ukrainian",
        "zh": "Chinese",
    }
    TOOL_DEFINITIONS = [
        {
            "type": "function",
            "function": {
                "name": "list_databases",
                "description": "List the databases in the current workspace.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_tables",
                "description": (
                    "List tables in the current workspace, optionally limited to a "
                    "database."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "database_id": {
                            "type": "integer",
                            "description": "Optional database id filter.",
                        }
                    },
                    "required": [],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_fields",
                "description": "List the fields of a table with their types.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_id": {"type": "integer", "description": "Table id."}
                    },
                    "required": ["table_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_views",
                "description": "List the views of a table.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_id": {"type": "integer", "description": "Table id."}
                    },
                    "required": ["table_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_rows",
                "description": (
                    "List or search rows of a table. Read-only: returns a paginated "
                    "list of rows."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_id": {"type": "integer", "description": "Table id."},
                        "search": {
                            "type": "string",
                            "description": "Optional text to search in the rows.",
                        },
                        "page": {
                            "type": "integer",
                            "description": "Page number, starting at 1.",
                        },
                        "size": {
                            "type": "integer",
                            "description": "Number of rows per page (max 50).",
                        },
                    },
                    "required": ["table_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "semantic_search_rows",
                "description": (
                    "Semantically search across the rows of the workspace tables "
                    "using pgvector embeddings. Returns the most relevant rows with "
                    "their table and row ids so you can cite them."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Natural language search query.",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of results (max 10).",
                        },
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "remember_fact",
                "description": (
                    "Save a durable fact in the shared workspace memory. Use it "
                    "when the user explicitly asks you to remember something. This "
                    "is a local write that does not need confirmation."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "content": {
                            "type": "string",
                            "description": (
                                "The fact to remember, as a clear standalone sentence."
                            ),
                        }
                    },
                    "required": ["content"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_documents",
                "description": (
                    "Semantically search the text documents uploaded to this "
                    "workspace. Returns the most relevant document excerpts with "
                    "their document id, name and relevance score so you can cite "
                    "them."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Natural language search query.",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of results (max 10).",
                        },
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "create_rows",
                "description": (
                    "Propose creating rows in a table using user field names. The "
                    "action is NOT executed immediately: it is returned to the user "
                    "for explicit confirmation in the interface."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_id": {"type": "integer", "description": "Table id."},
                        "rows": {
                            "type": "array",
                            "items": {"type": "object"},
                            "description": (
                                "Rows to create, mapping field names to values."
                            ),
                        },
                    },
                    "required": ["table_id", "rows"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "update_rows",
                "description": (
                    "Propose updating rows in a table using user field names. Each row "
                    "must contain its id. The action is NOT executed immediately: it is "
                    "returned to the user for explicit confirmation in the interface."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_id": {"type": "integer", "description": "Table id."},
                        "rows": {
                            "type": "array",
                            "items": {"type": "object"},
                            "description": (
                                "Rows to update, each containing id and the fields to "
                                "change."
                            ),
                        },
                    },
                    "required": ["table_id", "rows"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "create_fields",
                "description": (
                    "Propose adding one or more fields to an existing table. Each field "
                    "needs a name and a supported type (such as text, long_text, "
                    "number, date, boolean, single_select, multiple_select, email, url "
                    "or link_row) plus optional type-specific options. The action is NOT "
                    "executed immediately: it is returned to the user for explicit "
                    "confirmation in the interface."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_id": {"type": "integer", "description": "Table id."},
                        "fields": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "type": {"type": "string"},
                                },
                                "required": ["name", "type"],
                            },
                            "description": (
                                "Fields to add, each with name, type and optional "
                                "type-specific options."
                            ),
                        },
                    },
                    "required": ["table_id", "fields"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "create_view",
                "description": (
                    "Propose creating a view in a table. Supported types: grid, "
                    "gallery, form, kanban, calendar or timeline. The action is NOT "
                    "executed immediately: it is returned to the user for explicit "
                    "confirmation in the interface."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_id": {"type": "integer", "description": "Table id."},
                        "name": {
                            "type": "string",
                            "description": "Name of the new view.",
                        },
                        "type": {
                            "type": "string",
                            "description": (
                                "View type: grid, gallery, form, kanban, calendar or "
                                "timeline."
                            ),
                        },
                    },
                    "required": ["table_id", "name", "type"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "create_dashboard",
                "description": (
                    "Propose creating a dashboard application in the current "
                    "workspace. The action is NOT executed immediately: it is returned "
                    "to the user for explicit confirmation in the interface."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name of the new dashboard.",
                        }
                    },
                    "required": ["name"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "create_database_schema",
                "description": (
                    "Propose creating a new database application with one or more "
                    "tables and their fields in the current workspace. Each table gets "
                    "a primary 'Name' field automatically; the provided fields are "
                    "additional fields and must not include 'Name'. Use this single "
                    "proposal when the user asks to create an application, a database "
                    "or several tables from a description. The action is NOT executed "
                    "immediately: it is returned to the user for explicit confirmation "
                    "in the interface."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name of the new database.",
                        },
                        "tables": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "fields": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "name": {"type": "string"},
                                                "type": {"type": "string"},
                                            },
                                            "required": ["name", "type"],
                                        },
                                    },
                                },
                                "required": ["name", "fields"],
                            },
                            "description": (
                                "Tables to create in the new database, each with a "
                                "name and a list of additional fields."
                            ),
                        },
                    },
                    "required": ["name", "tables"],
                },
            },
        },
    ]

    def check_access(self, user, workspace: Workspace):
        if not WorkspaceUser.objects.filter(workspace=workspace, user=user).exists():
            raise UserNotInWorkspace()

    def list_chats(self, user, workspace: Workspace) -> Iterable[AssistantChat]:
        self.check_access(user, workspace)
        return AssistantChat.objects.filter(user=user, workspace=workspace)

    def create_chat(self, user, workspace: Workspace, title: str = "") -> AssistantChat:
        self.check_access(user, workspace)
        return AssistantChat.objects.create(
            user=user, workspace=workspace, title=title[:255]
        )

    def get_chat(self, user, workspace: Workspace, chat_uuid) -> AssistantChat:
        try:
            return AssistantChat.objects.get(
                uuid=chat_uuid, user=user, workspace=workspace
            )
        except AssistantChat.DoesNotExist as exc:
            raise KumaChatNotFound() from exc

    def get_chat_for_user(self, user, chat_uuid) -> AssistantChat:
        try:
            chat = AssistantChat.objects.select_related("workspace").get(
                uuid=chat_uuid, user=user
            )
        except AssistantChat.DoesNotExist as exc:
            raise KumaChatNotFound() from exc
        self.check_access(user, chat.workspace)
        return chat

    def delete_chat(self, user, chat_uuid):
        self.get_chat_for_user(user, chat_uuid).delete()

    def list_messages(self, chat: AssistantChat) -> List[AssistantChatMessage]:
        return list(chat.messages.all().order_by("id"))

    def list_tool_calls(self, chat: AssistantChat) -> List[AssistantToolCall]:
        return list(chat.tool_calls.all().order_by("id"))

    def get_ollama_settings(self, workspace: Workspace):
        workspace_settings = workspace.generative_ai_models_settings or {}
        ollama_settings = workspace_settings.get("ollama") or {}
        host = (
            ollama_settings.get("host")
            or settings.BASEROW_OLLAMA_HOST
            or self.DEFAULT_OLLAMA_HOST
        ).rstrip("/")
        models = ollama_settings.get("models") or settings.BASEROW_OLLAMA_MODELS or []
        return host, models

    def parse_model_id(self, model_id: str) -> Tuple[str, str]:
        model_id = (model_id or "").strip()
        if ":" in model_id:
            provider, model_name = model_id.split(":", 1)
            if provider in self.KNOWN_PROVIDERS and model_name:
                return provider, model_name
        return "ollama", model_id

    def get_model_type(self, provider: str):
        from baserow.core.generative_ai.registries import (
            generative_ai_model_type_registry,
        )

        return generative_ai_model_type_registry.get(provider)

    def get_available_models(self, workspace: Workspace) -> List[str]:
        models: List[str] = []
        ollama_error: Optional[KumaError] = None
        host, configured_models = self.get_ollama_settings(workspace)
        try:
            response = requests.get(f"{host}/api/tags", timeout=10)
            response.raise_for_status()
            data = response.json()
            installed_names = []
            for model in data.get("models", []):
                name = model.get("name")
                if not name:
                    continue
                capabilities = model.get("capabilities")
                if isinstance(capabilities, list) and capabilities:
                    if "completion" not in capabilities:
                        continue
                elif "embed" in name.lower():
                    continue
                installed_names.append(name)
            if not installed_names:
                ollama_error = KumaConfigurationError("No Ollama model is installed.")
            else:
                ordered = [
                    name for name in configured_models if name in installed_names
                ]
                ordered += [name for name in installed_names if name not in ordered]
                models.extend(ordered)
        except (requests.RequestException, ValueError) as exc:
            ollama_error = KumaUnavailableError(
                "The local Ollama server could not be reached."
            )
            logger.info("Ollama models unavailable: %s", exc)

        for provider in self.CLOUD_PROVIDERS:
            try:
                model_type = self.get_model_type(provider)
                if not model_type.is_enabled(workspace):
                    continue
                for name in model_type.get_enabled_models(workspace) or []:
                    if name:
                        models.append(f"{provider}:{name}")
            except Exception:
                logger.debug("Could not list %s models.", provider, exc_info=True)

        if not models:
            if ollama_error is not None:
                raise ollama_error
            raise KumaConfigurationError("No model is configured.")
        return models

    def resolve_model(
        self, workspace: Workspace, requested_model: Optional[str] = None
    ) -> str:
        requested_model = (requested_model or "").strip()
        if requested_model:
            return requested_model[:191]
        return self.get_available_models(workspace)[0]

    def get_system_prompt(self, user, workspace: Workspace) -> str:
        language = getattr(getattr(user, "profile", None), "language", None) or "en"
        language_name = self.LANGUAGE_NAMES.get(language, "English")
        context = self.build_workspace_context(user, workspace)
        context_json = json.dumps(context, ensure_ascii=False, default=str)
        memory_text = ""
        try:
            from baserow.core.assistant.memory import KumaMemoryService

            memory_text = KumaMemoryService().get_memory_prompt_text(workspace)
        except Exception:
            logger.debug("Could not load the Kuma workspace memory.", exc_info=True)
        memory_section = ""
        if memory_text:
            memory_section = (
                "Workspace memory (shared facts explicitly remembered for this "
                "workspace; use them when they are relevant):\n"
                f"{memory_text}\n"
            )
        return (
            "You are Kuma, the AI assistant embedded in Baserow. You help users "
            "understand and work with their workspace, databases, tables, fields, "
            "views and rows. Give concise, accurate and actionable answers. If you "
            "are not sure, say so.\n"
            f"Always answer in {language_name} (interface language code: {language}). "
            "If the user explicitly asks for another language, you may use it.\n"
            "You have read-only tools to inspect the current workspace and "
            "write-proposal tools (create_rows, update_rows, create_fields, "
            "create_view, create_dashboard, create_database_schema). Use the live "
            "tools whenever the user asks about existing databases, tables, fields, "
            "views or rows. Use semantic_search_rows for conceptual or fuzzy "
            "questions across workspace rows and cite the table name and row id from "
            "the results. Never invent table ids, field names or row values.\n"
            "When the user asks to create an application, a database or a set of "
            "tables from a description, use create_database_schema once with all the "
            "tables and fields in a single proposal instead of splitting it into "
            "multiple proposals. Use create_fields to add fields to an existing "
            "table, create_view to add a view (grid, gallery, form, kanban, calendar "
            "or timeline) and create_dashboard to add a dashboard.\n"
            "Use remember_fact to store a durable shared fact in the workspace memory "
            "when the user explicitly asks you to remember it or when a stable fact "
            "is clearly worth keeping for future conversations. Use search_documents "
            "to semantically search the text documents uploaded to this workspace "
            "when the answer may be in them, and cite the document name from the "
            "results.\n"
            "These write-proposal tools do NOT execute immediately: they create a "
            "proposal that the user must explicitly confirm in the interface. Never "
            "claim that a write is done before the user confirms it; tell the user "
            "to confirm the proposed action. Deleting data is not available.\n"
            f"{memory_section}"
            "Workspace context (JSON):\n"
            f"{context_json}"
        )

    def build_workspace_context(self, user, workspace: Workspace) -> dict:
        from baserow.contrib.database.mcp.services import (
            get_table_schema,
            get_workspace,
            list_databases,
            list_tables,
        )

        context = {"workspace": {"id": workspace.id, "name": workspace.name}}
        try:
            info = get_workspace(user, workspace)
            context["workspace"] = {
                "id": info["id"],
                "name": info["name"],
                "members_count": info["members_count"],
            }
            databases = list_databases(user, workspace)
            context["databases"] = [
                {"id": db.id, "name": db.name} for db in databases[:30]
            ]
            tables = list(list_tables(user, workspace))[:40]
            schemas = get_table_schema(user, workspace, [table.id for table in tables])
            context["tables"] = [
                {
                    "id": schema["id"],
                    "name": schema["name"],
                    "database_id": schema["database_id"],
                    "fields": [
                        {"name": field["name"], "type": field["type"]}
                        for field in schema["fields"][:30]
                    ],
                }
                for schema in schemas
            ]
        except Exception:
            logger.warning("Could not build the Kuma workspace context.", exc_info=True)
        return context

    def _slim_result(self, result: Any) -> Any:
        try:
            dumped = json.dumps(result, ensure_ascii=False, default=str)
        except Exception:
            return {"result": str(result)[: self.MAX_TOOL_RESULT_CHARS]}
        if len(dumped) <= 4000:
            return result
        return {"truncated": dumped[:4000]}

    def execute_tool(
        self, user, workspace: Workspace, name: str, arguments: Any
    ) -> Any:
        from baserow.contrib.database.mcp import services as mcp

        try:
            if isinstance(arguments, str):
                arguments = json.loads(arguments or "{}")
            if not isinstance(arguments, dict):
                arguments = {}

            def get_int(key: str, required: bool = False) -> Optional[int]:
                value = arguments.get(key)
                if value is None or value == "":
                    if required:
                        raise ValueError(f"Missing required argument '{key}'.")
                    return None
                return int(value)

            if name == "list_databases":
                return [
                    {"id": db.id, "name": db.name}
                    for db in mcp.list_databases(user, workspace)
                ]
            if name == "list_tables":
                database_id = get_int("database_id")
                return [
                    {
                        "id": table.id,
                        "name": table.name,
                        "database_id": table.database_id,
                    }
                    for table in mcp.list_tables(
                        user, workspace, database_id=database_id
                    )
                ]
            if name == "list_fields":
                table_id = get_int("table_id", required=True)
                return mcp.list_fields(user, workspace, table_id)
            if name == "list_views":
                table_id = get_int("table_id", required=True)
                return mcp.list_views(user, workspace, table_id)
            if name == "list_rows":
                table_id = get_int("table_id", required=True)
                page = max(1, get_int("page") or 1)
                size = max(1, min(get_int("size") or 20, 50))
                search = str(arguments.get("search") or "")
                return mcp.list_rows(
                    user,
                    workspace,
                    table_id,
                    search=search,
                    page=page,
                    size=size,
                )
            if name == "semantic_search_rows":
                query = str(arguments.get("query") or "").strip()
                if not query:
                    raise ValueError("The query cannot be empty.")
                limit = max(1, min(get_int("limit") or 5, 10))
                return self.semantic_search_rows(user, workspace, query, limit)
            if name == "remember_fact":
                content = str(arguments.get("content") or "").strip()
                if not content:
                    raise ValueError("The fact content cannot be empty.")
                from baserow.core.assistant.memory import KumaMemoryService

                memory = KumaMemoryService().add_memory(
                    workspace, user, content, source="chat"
                )
                return {"saved": True, "id": memory.id}
            if name == "search_documents":
                query = str(arguments.get("query") or "").strip()
                if not query:
                    raise ValueError("The query cannot be empty.")
                limit = max(1, min(get_int("limit") or 5, 10))
                from baserow.core.assistant.memory import KumaMemoryService

                return KumaMemoryService().search_documents(workspace, query, limit)
            return {"error": f"Unknown tool '{name}'."}
        except Exception as exc:
            logger.info("Kuma tool %s failed: %s", name, exc)
            return {"error": str(exc) or exc.__class__.__name__}

    # ------------------------------------------------------------------
    # RAG / pgvector semantic search
    # ------------------------------------------------------------------

    def get_embedding_model(self, workspace: Workspace) -> str:
        workspace_settings = workspace.generative_ai_models_settings or {}
        ollama_settings = workspace_settings.get("ollama") or {}
        configured = ollama_settings.get("embeddings_model")
        if configured:
            return configured
        host, _ = self.get_ollama_settings(workspace)
        try:
            response = requests.get(f"{host}/api/tags", timeout=10)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise KumaUnavailableError(
                "The local Ollama server could not be reached."
            ) from exc
        for model in data.get("models", []):
            name = model.get("name") or ""
            if "embed" in name.lower():
                return name
        raise KumaConfigurationError("No Ollama embedding model is installed.")

    def _embed_texts(self, workspace: Workspace, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        host, _ = self.get_ollama_settings(workspace)
        model = self.get_embedding_model(workspace)
        try:
            response = requests.post(
                f"{host}/api/embed",
                json={"model": model, "input": texts},
                timeout=120,
            )
        except requests.RequestException as exc:
            raise KumaUnavailableError(
                "The local Ollama embedding server could not be reached."
            ) from exc
        if response.status_code != 200:
            raise KumaProviderError(
                f"The embedding provider returned an error ({response.status_code})."
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise KumaProviderError(
                "The embedding provider returned an invalid response."
            ) from exc
        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise KumaProviderError(
                "The embedding provider returned an unexpected number of vectors."
            )
        for embedding in embeddings:
            if len(embedding) != self.EMBEDDING_DIMENSIONS:
                raise KumaProviderError(
                    "The embedding provider must return 768 dimensions."
                )
        return embeddings

    def _embed_query(self, workspace: Workspace, text: str) -> List[float]:
        return self._embed_texts(workspace, [text])[0]

    def _build_chunk_content(self, table, row: dict) -> str:
        lines = [f"Table: {table.name} (id={table.id})", f"Row id: {row.get('id')}"]
        for key, value in row.items():
            if key == "id" or value in (None, "", [], {}):
                continue
            lines.append(f"{key}: {value}")
        return "\n".join(lines)[:4000]

    def _ensure_rag_schema(self):
        from django.db import connection

        table = AssistantChunk._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            cursor.execute(
                f"ALTER TABLE {table} "
                "ADD COLUMN IF NOT EXISTS embedding_vec vector(768);"
            )

    def _vector_literal(self, vector: List[float]) -> str:
        return "[" + ",".join(str(float(value)) for value in vector) + "]"

    def ensure_workspace_index(
        self, user, workspace: Workspace, force: bool = False
    ) -> int:
        from django.db import connection

        from baserow.contrib.database.mcp import services as mcp

        self._ensure_rag_schema()
        if not force:
            latest = (
                AssistantChunk.objects.filter(workspace=workspace)
                .order_by("-updated_on")
                .values_list("updated_on", flat=True)
                .first()
            )
            if latest and timezone.now() - latest < timedelta(
                seconds=self.RAG_INDEX_TTL_SECONDS
            ):
                return AssistantChunk.objects.filter(workspace=workspace).count()

        tables = list(mcp.list_tables(user, workspace))[: self.MAX_RAG_TABLES]
        table_ids = [table.id for table in tables]
        AssistantChunk.objects.filter(
            workspace=workspace, table_id__in=table_ids
        ).delete()

        chunk_table = AssistantChunk._meta.db_table
        total = 0
        for table in tables:
            rows = []
            page = 1
            while len(rows) < self.MAX_RAG_ROWS_PER_TABLE:
                data = mcp.list_rows(user, workspace, table.id, page=page, size=50)
                batch = data.get("results") or []
                if not batch:
                    break
                rows.extend(batch[: self.MAX_RAG_ROWS_PER_TABLE - len(rows)])
                if len(batch) < 50:
                    break
                page += 1
            entries = [
                (row.get("id"), self._build_chunk_content(table, row))
                for row in rows
                if row.get("id") is not None
            ]
            for start in range(0, len(entries), self.RAG_EMBED_BATCH_SIZE):
                batch = entries[start : start + self.RAG_EMBED_BATCH_SIZE]
                vectors = self._embed_texts(
                    workspace, [content for _, content in batch]
                )
                created = AssistantChunk.objects.bulk_create(
                    [
                        AssistantChunk(
                            workspace=workspace,
                            table_id=table.id,
                            row_id=row_id,
                            table_name=table.name,
                            content=content,
                        )
                        for (row_id, content) in batch
                    ]
                )
                with connection.cursor() as cursor:
                    for chunk, vector in zip(created, vectors):
                        cursor.execute(
                            f"UPDATE {chunk_table} SET embedding_vec = %s::vector "  # noqa: S608
                            "WHERE id = %s",
                            (self._vector_literal(vector), chunk.id),
                        )
                total += len(created)
        return total

    def semantic_search_rows(
        self, user, workspace: Workspace, query: str, limit: int = 5
    ) -> list:
        from django.db import connection

        from baserow.contrib.database.mcp import services as mcp

        self._ensure_rag_schema()
        self.ensure_workspace_index(user, workspace)
        allowed_tables = {
            table.id: table.name for table in mcp.list_tables(user, workspace)
        }
        if not allowed_tables:
            return []
        vector = self._embed_query(workspace, query)
        chunk_table = AssistantChunk._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT table_id, table_name, row_id, content, "  # noqa: S608
                f"embedding_vec <=> %s::vector AS distance "
                f"FROM {chunk_table} "
                "WHERE workspace_id = %s AND table_id = ANY(%s) "
                "AND embedding_vec IS NOT NULL "
                "ORDER BY distance LIMIT %s",
                [
                    self._vector_literal(vector),
                    workspace.id,
                    list(allowed_tables.keys()),
                    limit,
                ],
            )
            rows = cursor.fetchall()
        return [
            {
                "table_id": row[0],
                "table_name": row[1],
                "row_id": row[2],
                "content": row[3][:1500],
                "score": round(1 - float(row[4]), 4),
            }
            for row in rows
        ]

    # ------------------------------------------------------------------
    # Tool journal and write proposals
    # ------------------------------------------------------------------

    def serialize_tool_call(self, tool_call: AssistantToolCall) -> dict:
        return {
            "id": tool_call.id,
            "message_id": tool_call.message_id,
            "name": tool_call.name,
            "arguments": tool_call.arguments,
            "result": tool_call.result,
            "status": tool_call.status,
            "requires_confirmation": tool_call.requires_confirmation,
            "summary": tool_call.summary,
            "created_on": (
                tool_call.created_on.isoformat() if tool_call.created_on else None
            ),
            "executed_on": (
                tool_call.executed_on.isoformat() if tool_call.executed_on else None
            ),
        }

    def _require_arguments_dict(self, arguments: Any) -> dict:
        if not isinstance(arguments, dict):
            raise ValueError("The tool arguments must be an object.")
        return arguments

    def _require_int(self, arguments: dict, key: str) -> int:
        value = arguments.get(key)
        if value is None or value == "":
            raise ValueError(f"Missing required argument '{key}'.")
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"The '{key}' argument must be an integer.") from exc

    def _validate_name(self, value: Any, label: str, max_length: int = 255) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"The '{label}' argument must be a non-empty string.")
        name = value.strip()
        if len(name) > max_length:
            raise ValueError(
                f"The '{label}' argument must be at most {max_length} characters "
                "long."
            )
        return name

    def _get_table_for_action(self, user, workspace: Workspace, table_id: int):
        from baserow.contrib.database.mcp import services as mcp

        try:
            return mcp.get_table(user, workspace, table_id)
        except Exception as exc:
            raise ValueError(
                f"Table {table_id} was not found in this workspace or is not "
                "accessible."
            ) from exc

    def _normalize_field_specs(
        self,
        fields: Any,
        existing_names: Optional[Iterable[str]] = None,
        reserved_names: Iterable[str] = (),
        allow_empty: bool = False,
        context: str = "fields",
    ) -> List[dict]:
        from baserow.contrib.database.fields.registries import field_type_registry

        if not isinstance(fields, list) or (not fields and not allow_empty):
            raise ValueError(f"The '{context}' argument must be a non-empty list.")
        if len(fields) > self.MAX_SCHEMA_FIELDS_PER_TABLE:
            raise ValueError(
                f"At most {self.MAX_SCHEMA_FIELDS_PER_TABLE} fields are allowed "
                "per table."
            )
        existing = {
            str(name).strip().lower() for name in (existing_names or []) if name
        }
        reserved = {str(name).strip().lower() for name in reserved_names if name}
        seen = set()
        normalized = []
        for index, raw in enumerate(fields):
            if not isinstance(raw, dict):
                raise ValueError(
                    f"Field #{index + 1} in '{context}' must be an object."
                )
            spec = dict(raw)
            raw_name = spec.get("name")
            if not isinstance(raw_name, str) or not raw_name.strip():
                raise ValueError(
                    f"Field #{index + 1} in '{context}' must have a non-empty "
                    "'name'."
                )
            field_name = raw_name.strip()
            raw_type = spec.get("type")
            if not isinstance(raw_type, str) or not raw_type.strip():
                raise ValueError(
                    f"Field '{field_name}' must have a non-empty 'type'."
                )
            field_type = raw_type.strip()
            try:
                field_type_registry.get(field_type)
            except Exception as exc:
                raise ValueError(
                    f"Unsupported field type '{field_type}' for field "
                    f"'{field_name}'."
                ) from exc
            if len(field_name) > 255:
                raise ValueError(
                    f"Field name '{field_name[:40]}...' is too long (max 255 "
                    "characters)."
                )
            key = field_name.lower()
            if key in seen:
                raise ValueError(f"Duplicate field name '{field_name}'.")
            if key in existing:
                raise ValueError(
                    f"A field named '{field_name}' already exists in the table."
                )
            if key in reserved:
                raise ValueError(
                    f"The field name '{field_name}' is reserved for the primary "
                    "field."
                )
            if spec.get("primary"):
                raise ValueError(
                    f"Field '{field_name}' cannot set 'primary' in a proposal."
                )
            seen.add(key)
            spec["name"] = field_name
            spec["type"] = field_type
            normalized.append(spec)
        return normalized

    def _prepare_create_fields(self, user, workspace: Workspace, arguments: Any):
        from baserow.contrib.database.mcp import services as mcp

        arguments = self._require_arguments_dict(arguments)
        table_id = self._require_int(arguments, "table_id")
        table = self._get_table_for_action(user, workspace, table_id)
        existing_names = [
            field.get("name")
            for field in mcp.list_fields(user, workspace, table_id)
            if field.get("name")
        ]
        fields = self._normalize_field_specs(
            arguments.get("fields"), existing_names=existing_names
        )
        return {"table_id": table_id, "table": table, "fields": fields}

    def _prepare_create_view(self, user, workspace: Workspace, arguments: Any):
        arguments = self._require_arguments_dict(arguments)
        table_id = self._require_int(arguments, "table_id")
        table = self._get_table_for_action(user, workspace, table_id)
        name = self._validate_name(arguments.get("name"), "name")
        view_type = arguments.get("type")
        if not isinstance(view_type, str) or view_type.strip() not in (
            self.SUPPORTED_VIEW_TYPES
        ):
            raise ValueError(
                "The view 'type' must be one of: "
                f"{', '.join(self.SUPPORTED_VIEW_TYPES)}."
            )
        return {
            "table_id": table_id,
            "table": table,
            "name": name,
            "type": view_type.strip(),
        }

    def _prepare_create_dashboard(self, user, workspace: Workspace, arguments: Any):
        from baserow.contrib.database.mcp import services as mcp

        arguments = self._require_arguments_dict(arguments)
        mcp.get_workspace(user, workspace)
        name = self._validate_name(arguments.get("name"), "name", max_length=160)
        return {"name": name}

    def _prepare_create_database_schema(
        self, user, workspace: Workspace, arguments: Any
    ):
        from baserow.contrib.database.mcp import services as mcp

        arguments = self._require_arguments_dict(arguments)
        mcp.get_workspace(user, workspace)
        database_name = self._validate_name(
            arguments.get("name"), "name", max_length=160
        )
        raw_tables = arguments.get("tables")
        if not isinstance(raw_tables, list) or not raw_tables:
            raise ValueError("The 'tables' argument must be a non-empty list.")
        if len(raw_tables) > self.MAX_SCHEMA_TABLES:
            raise ValueError(
                f"At most {self.MAX_SCHEMA_TABLES} tables are allowed per action."
            )
        seen_tables = set()
        tables = []
        for index, raw_table in enumerate(raw_tables):
            if not isinstance(raw_table, dict):
                raise ValueError(f"Table #{index + 1} must be an object.")
            raw_name = raw_table.get("name")
            if not isinstance(raw_name, str) or not raw_name.strip():
                raise ValueError(
                    f"Table #{index + 1} must have a non-empty 'name'."
                )
            table_name = raw_name.strip()
            key = table_name.lower()
            if key in seen_tables:
                raise ValueError(f"Duplicate table name '{table_name}'.")
            seen_tables.add(key)
            raw_fields = raw_table.get("fields")
            if raw_fields is None:
                raw_fields = []
            fields = self._normalize_field_specs(
                raw_fields,
                reserved_names=("Name",),
                allow_empty=True,
                context=f"tables[{index}].fields",
            )
            tables.append({"name": table_name, "fields": fields})
        return {"name": database_name, "tables": tables}

    def _delete_application_for_action(
        self, user, workspace: Workspace, application_id: int, expected_type: str
    ):
        from baserow.core.actions import DeleteApplicationActionType
        from baserow.core.models import Application
        from baserow.core.registries import application_type_registry

        application = Application.objects.filter(
            id=application_id, workspace=workspace, trashed=False
        ).first()
        if application is None:
            raise KumaActionError(
                f"Application {application_id} was not found in this workspace."
            )
        application_type = application_type_registry.get_by_model(
            application.specific_class
        )
        if application_type.type != expected_type:
            raise KumaActionError(
                f"Application {application_id} is not a {expected_type}."
            )
        DeleteApplicationActionType.do(user, application)

    def _validate_write_arguments(
        self, user, workspace: Workspace, name: str, arguments: Any
    ) -> Tuple[int, list, Any]:
        from baserow.contrib.database.mcp import services as mcp

        if not isinstance(arguments, dict):
            raise ValueError("The tool arguments must be an object.")
        table_id = int(arguments.get("table_id"))
        rows = arguments.get("rows")
        if not isinstance(rows, list) or not rows:
            raise ValueError("The 'rows' argument must be a non-empty list.")
        if len(rows) > self.MAX_WRITE_ROWS:
            raise ValueError(
                f"At most {self.MAX_WRITE_ROWS} rows are allowed per action."
            )
        if not all(isinstance(row, dict) for row in rows):
            raise ValueError("Each row must be an object of field names and values.")
        table = mcp.get_table(user, workspace, table_id)
        model = table.get_model()
        if name == "update_rows":
            for row in rows:
                if "id" not in row:
                    raise ValueError("Each updated row must contain its id.")
            # Validate field names by converting them like the write service does.
            mcp._map_user_field_names(model, rows)
        else:
            mcp._map_user_field_names(model, rows)
        return table_id, rows, table

    def run_tool_call(
        self,
        user,
        workspace: Workspace,
        chat: AssistantChat,
        name: str,
        arguments: Any,
        tool_call_ids: Optional[list] = None,
    ) -> Tuple[Any, list]:
        from baserow.contrib.database.mcp import services as mcp

        events = [{"type": "tool", "status": "start", "name": name}]
        if isinstance(arguments, dict):
            journal_arguments = arguments
        else:
            journal_arguments = {"raw": arguments}

        if name in self.CONFIRMATION_TOOLS:
            try:
                if name in ("create_rows", "update_rows"):
                    table_id, rows, table = self._validate_write_arguments(
                        user, workspace, name, arguments
                    )
                    if name == "create_rows":
                        summary = f"Create {len(rows)} row(s) in table '{table.name}'"
                        undo_data = {"table_id": table_id}
                        result = {
                            "table_name": table.name,
                            "rows": rows,
                            "preview": True,
                        }
                    else:
                        previous_rows = []
                        previous_map = {}
                        for row in rows:
                            row_id = int(row["id"])
                            previous = mcp.get_row(user, workspace, table_id, row_id)
                            previous_rows.append(previous)
                            previous_map[row_id] = previous
                        restored_rows = []
                        for row in rows:
                            row_id = int(row["id"])
                            previous = previous_map[row_id]
                            restore = {"id": row_id}
                            for key in row.keys():
                                if key == "id":
                                    continue
                                if key in previous:
                                    restore[key] = previous[key]
                            restored_rows.append(restore)
                        summary = (
                            f"Update {len(rows)} row(s) in table '{table.name}'"
                        )
                        undo_data = {
                            "table_id": table_id,
                            "previous_rows": restored_rows,
                        }
                        result = {
                            "table_name": table.name,
                            "rows": rows,
                            "previous_rows": previous_rows,
                            "preview": True,
                        }
                elif name == "create_fields":
                    prepared = self._prepare_create_fields(user, workspace, arguments)
                    table = prepared["table"]
                    table_id = prepared["table_id"]
                    fields = prepared["fields"]
                    summary = f"Create {len(fields)} field(s) in table '{table.name}'"
                    undo_data = {"table_id": table_id}
                    result = {
                        "table_name": table.name,
                        "fields": fields,
                        "preview": True,
                    }
                elif name == "create_view":
                    prepared = self._prepare_create_view(user, workspace, arguments)
                    table = prepared["table"]
                    table_id = prepared["table_id"]
                    view_name = prepared["name"]
                    view_type = prepared["type"]
                    summary = (
                        f"Create view '{view_name}' ({view_type}) in table "
                        f"'{table.name}'"
                    )
                    undo_data = {"table_id": table_id, "view_type": view_type}
                    result = {
                        "table_name": table.name,
                        "view": {"name": view_name, "type": view_type},
                        "preview": True,
                    }
                elif name == "create_dashboard":
                    prepared = self._prepare_create_dashboard(
                        user, workspace, arguments
                    )
                    dashboard_name = prepared["name"]
                    summary = f"Create dashboard '{dashboard_name}'"
                    undo_data = {"application_type": "dashboard"}
                    result = {
                        "name": dashboard_name,
                        "type": "dashboard",
                        "preview": True,
                    }
                elif name == "create_database_schema":
                    prepared = self._prepare_create_database_schema(
                        user, workspace, arguments
                    )
                    database_name = prepared["name"]
                    tables = prepared["tables"]
                    table_names = ", ".join(table["name"] for table in tables)
                    summary = (
                        f"Create database '{database_name}' with {len(tables)} "
                        f"table(s): {table_names}"
                    )
                    undo_data = {"database_name": database_name}
                    result = {
                        "database_name": database_name,
                        "tables": tables,
                        "preview": True,
                    }
                else:
                    raise KumaActionError("Unsupported action type.")
                tool_call = AssistantToolCall.objects.create(
                    chat=chat,
                    name=name,
                    arguments=journal_arguments,
                    result=result,
                    undo_data=undo_data,
                    status=AssistantToolCall.Status.PENDING,
                    requires_confirmation=True,
                    summary=summary,
                )
                if tool_call_ids is not None:
                    tool_call_ids.append(tool_call.id)
                events.append(
                    {
                        "type": "action",
                        "action": self.serialize_tool_call(tool_call),
                    }
                )
                events.append(
                    {
                        "type": "tool",
                        "status": "done",
                        "name": name,
                        "run_id": tool_call.id,
                        "pending": True,
                    }
                )
                return (
                    {
                        "status": "pending_confirmation",
                        "action_id": tool_call.id,
                        "summary": summary,
                        "message": (
                            "The action has been proposed to the user and requires "
                            "explicit confirmation in the interface before execution."
                        ),
                    },
                    events,
                )
            except Exception as exc:
                logger.info("Kuma write proposal %s failed: %s", name, exc)
                result = {"error": str(exc) or exc.__class__.__name__}
                tool_call = AssistantToolCall.objects.create(
                    chat=chat,
                    name=name,
                    arguments=journal_arguments,
                    result=self._slim_result(result),
                    status=AssistantToolCall.Status.ERROR,
                    requires_confirmation=False,
                    summary=f"Failed to prepare {name}",
                )
                if tool_call_ids is not None:
                    tool_call_ids.append(tool_call.id)
                events.append(
                    {
                        "type": "tool",
                        "status": "done",
                        "name": name,
                        "run_id": tool_call.id,
                        "ok": False,
                    }
                )
                return result, events

        result = self.execute_tool(user, workspace, name, arguments)
        error = isinstance(result, dict) and "error" in result
        tool_call = AssistantToolCall.objects.create(
            chat=chat,
            name=name,
            arguments=journal_arguments,
            result=self._slim_result(result),
            status=(
                AssistantToolCall.Status.ERROR
                if error
                else AssistantToolCall.Status.SUCCESS
            ),
            requires_confirmation=False,
            summary=f"{name}",
        )
        if tool_call_ids is not None:
            tool_call_ids.append(tool_call.id)
        events.append(
            {
                "type": "tool",
                "status": "done",
                "name": name,
                "run_id": tool_call.id,
                "ok": not error,
            }
        )
        return result, events

    def get_tool_call_for_user(
        self, user, chat_uuid, tool_call_id: int
    ) -> Tuple[AssistantChat, AssistantToolCall]:
        chat = self.get_chat_for_user(user, chat_uuid)
        try:
            tool_call = AssistantToolCall.objects.get(id=tool_call_id, chat=chat)
        except AssistantToolCall.DoesNotExist as exc:
            raise KumaToolCallNotFound() from exc
        return chat, tool_call

    @transaction.atomic
    def confirm_tool_call(
        self, user, chat_uuid, tool_call_id: int
    ) -> AssistantToolCall:
        from baserow.contrib.database.mcp import services as mcp

        chat, tool_call = self.get_tool_call_for_user(user, chat_uuid, tool_call_id)
        if (
            not tool_call.requires_confirmation
            or tool_call.status != AssistantToolCall.Status.PENDING
        ):
            raise KumaActionError("This action is not pending confirmation.")
        workspace = chat.workspace
        arguments = tool_call.arguments or {}
        try:
            if tool_call.name in ("create_rows", "update_rows"):
                table_id = int(arguments.get("table_id"))
                rows = arguments.get("rows") or []
                if tool_call.name == "create_rows":
                    created = mcp.create_rows(user, workspace, table_id, rows)
                    row_ids = [row.get("id") for row in created if row.get("id")]
                    tool_call.result = {"rows": created}
                    tool_call.undo_data = {
                        **(tool_call.undo_data or {}),
                        "table_id": table_id,
                        "row_ids": row_ids,
                    }
                else:
                    updated = mcp.update_rows(user, workspace, table_id, rows)
                    tool_call.result = {"rows": updated}
            elif tool_call.name == "create_fields":
                from baserow.contrib.database.mcp import services as mcp

                table_id = int(arguments.get("table_id"))
                fields = arguments.get("fields") or []
                created = mcp.create_fields(user, workspace, table_id, fields)
                field_ids = [field.get("id") for field in created if field.get("id")]
                tool_call.result = {"fields": created}
                tool_call.undo_data = {
                    **(tool_call.undo_data or {}),
                    "table_id": table_id,
                    "field_ids": field_ids,
                }
            elif tool_call.name == "create_view":
                from baserow.contrib.database.views.actions import (
                    CreateViewActionType,
                )

                table_id = int(arguments.get("table_id"))
                view_name = arguments.get("name")
                view_type = arguments.get("type")
                table = self._get_table_for_action(user, workspace, table_id)
                view = CreateViewActionType.do(
                    user, table, view_type, name=view_name
                )
                tool_call.result = {
                    "id": view.id,
                    "name": view.name,
                    "type": view_type,
                    "table_id": table_id,
                }
                tool_call.undo_data = {
                    **(tool_call.undo_data or {}),
                    "table_id": table_id,
                    "view_id": view.id,
                    "view_type": view_type,
                    "name": view.name,
                }
            elif tool_call.name == "create_dashboard":
                from baserow.core.actions import CreateApplicationActionType

                dashboard_name = arguments.get("name")
                application = CreateApplicationActionType.do(
                    user, workspace, "dashboard", name=dashboard_name
                )
                tool_call.result = {
                    "id": application.id,
                    "name": application.name,
                    "type": "dashboard",
                }
                tool_call.undo_data = {
                    **(tool_call.undo_data or {}),
                    "application_type": "dashboard",
                    "application_id": application.id,
                }
            elif tool_call.name == "create_database_schema":
                from baserow.core.actions import DeleteApplicationActionType
                from baserow.core.models import Application

                database_name = arguments.get("name")
                table_specs = arguments.get("tables") or []
                database = mcp.create_database(user, workspace, database_name)
                application = Application.objects.get(id=database.id)
                created_tables = []
                try:
                    for table_spec in table_specs:
                        created_tables.append(
                            mcp.create_table(
                                user,
                                workspace,
                                database.id,
                                table_spec["name"],
                                table_spec.get("fields") or [],
                            )
                        )
                except Exception:
                    try:
                        DeleteApplicationActionType.do(user, application)
                    except Exception:
                        logger.warning(
                            "Could not clean up the partially created database %s.",
                            application.id,
                            exc_info=True,
                        )
                    raise
                tool_call.result = {
                    "database": {"id": database.id, "name": database.name},
                    "tables": created_tables,
                }
                tool_call.undo_data = {
                    **(tool_call.undo_data or {}),
                    "database_id": database.id,
                    "tables": [
                        {"id": table["id"], "name": table["name"]}
                        for table in created_tables
                    ],
                }
            else:
                raise KumaActionError("Unsupported action type.")
        except KumaActionError:
            raise
        except Exception as exc:
            logger.info("Kuma action confirmation failed: %s", exc)
            raise KumaActionError("The action could not be executed.") from exc
        tool_call.status = AssistantToolCall.Status.CONFIRMED
        tool_call.executed_on = timezone.now()
        tool_call.save()
        return tool_call

    def reject_tool_call(self, user, chat_uuid, tool_call_id: int) -> AssistantToolCall:
        chat, tool_call = self.get_tool_call_for_user(user, chat_uuid, tool_call_id)
        if (
            not tool_call.requires_confirmation
            or tool_call.status != AssistantToolCall.Status.PENDING
        ):
            raise KumaActionError("This action is not pending confirmation.")
        tool_call.status = AssistantToolCall.Status.REJECTED
        tool_call.save(update_fields=["status", "updated_on"])
        return tool_call

    @transaction.atomic
    def undo_tool_call(self, user, chat_uuid, tool_call_id: int) -> AssistantToolCall:
        from baserow.contrib.database.mcp import services as mcp

        chat, tool_call = self.get_tool_call_for_user(user, chat_uuid, tool_call_id)
        if tool_call.status != AssistantToolCall.Status.CONFIRMED:
            raise KumaActionError("Only a confirmed action can be undone.")
        workspace = chat.workspace
        undo_data = tool_call.undo_data or {}
        arguments = tool_call.arguments or {}
        try:
            if tool_call.name in ("create_rows", "update_rows"):
                table_id = int(undo_data.get("table_id") or arguments.get("table_id"))
                if tool_call.name == "create_rows":
                    row_ids = undo_data.get("row_ids") or [
                        row.get("id")
                        for row in (tool_call.result or {}).get("rows", [])
                        if row.get("id")
                    ]
                    if row_ids:
                        mcp.delete_rows(user, workspace, table_id, row_ids)
                else:
                    previous_rows = undo_data.get("previous_rows") or []
                    if previous_rows:
                        mcp.update_rows(user, workspace, table_id, previous_rows)
            elif tool_call.name == "create_fields":
                table_id = int(undo_data.get("table_id") or arguments.get("table_id"))
                field_ids = undo_data.get("field_ids") or [
                    field.get("id")
                    for field in (tool_call.result or {}).get("fields", [])
                    if field.get("id")
                ]
                if field_ids:
                    mcp.delete_fields(user, workspace, field_ids)
            elif tool_call.name == "create_view":
                from baserow.contrib.database.views.actions import (
                    DeleteViewActionType,
                )
                from baserow.contrib.database.views.models import View

                view_id = int(
                    undo_data.get("view_id") or (tool_call.result or {}).get("id")
                )
                view = View.objects.filter(
                    id=view_id, table__database__workspace=workspace
                ).first()
                if view is None:
                    raise KumaActionError(
                        f"View {view_id} was not found in this workspace."
                    )
                mcp.get_table(user, workspace, view.table_id)
                DeleteViewActionType.do(user, view)
            elif tool_call.name == "create_dashboard":
                application_id = int(
                    undo_data.get("application_id")
                    or (tool_call.result or {}).get("id")
                )
                self._delete_application_for_action(
                    user, workspace, application_id, "dashboard"
                )
            elif tool_call.name == "create_database_schema":
                database_id = int(
                    undo_data.get("database_id")
                    or (tool_call.result or {}).get("database", {}).get("id")
                )
                self._delete_application_for_action(
                    user, workspace, database_id, "database"
                )
            else:
                raise KumaActionError("Unsupported action type.")
        except KumaActionError:
            raise
        except Exception as exc:
            logger.info("Kuma action undo failed: %s", exc)
            raise KumaActionError("The action could not be undone.") from exc
        tool_call.status = AssistantToolCall.Status.UNDONE
        tool_call.undo_data = {**undo_data, "undone": True}
        tool_call.save()
        return tool_call

    # ------------------------------------------------------------------
    # Ollama / cloud streaming
    # ------------------------------------------------------------------

    def _safe_record_usage(
        self,
        workspace: Workspace,
        user,
        chat: Optional[AssistantChat],
        model: str,
        operation: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
    ):
        try:
            return record_usage(
                workspace,
                user,
                chat,
                model,
                operation,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )
        except Exception as exc:
            logger.debug("Kuma usage recording failed: %s", exc)
            return None

    def _stream_ollama_once(
        self,
        host: str,
        model: str,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        should_cancel=None,
        usage_out: Optional[dict] = None,
    ):
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "think": False,
        }
        if tools:
            payload["tools"] = tools
        try:
            response = requests.post(
                f"{host}/api/chat",
                json=payload,
                stream=True,
                timeout=(10, 180),
            )
        except requests.RequestException as exc:
            raise KumaUnavailableError(
                "The local Ollama server could not be reached."
            ) from exc

        try:
            if response.status_code != 200:
                body = ""
                try:
                    body = response.text[:500]
                except Exception:
                    pass
                if tools and response.status_code == 400 and "tool" in body.lower():
                    raise KumaToolsUnsupportedError(
                        "The selected model does not support tools."
                    )
                raise KumaProviderError(
                    f"Ollama returned an error ({response.status_code})."
                )

            content_parts: list[str] = []
            tool_calls: list[dict] = []
            seen_tool_calls: set[str] = set()
            try:
                for raw_line in response.iter_lines(decode_unicode=True):
                    if should_cancel is not None and should_cancel():
                        raise KumaCancelledError()
                    if not raw_line:
                        continue
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except ValueError:
                        continue
                    if chunk.get("error"):
                        raise KumaProviderError(str(chunk["error"])[:300])
                    message = chunk.get("message") or {}
                    delta = message.get("content") or ""
                    if delta:
                        content_parts.append(delta)
                        yield {"type": "token", "content": delta}
                    for tool_call in message.get("tool_calls") or []:
                        key = json.dumps(tool_call, sort_keys=True, default=str)
                        if key not in seen_tool_calls:
                            seen_tool_calls.add(key)
                            tool_calls.append(tool_call)
                    if chunk.get("done"):
                        if usage_out is not None:
                            for key, source in (
                                ("prompt_tokens", "prompt_eval_count"),
                                ("completion_tokens", "eval_count"),
                            ):
                                try:
                                    value = max(0, int(chunk.get(source) or 0))
                                except (TypeError, ValueError):
                                    value = 0
                                if value:
                                    usage_out[key] = usage_out.get(key, 0) + value
                        break
            except requests.RequestException as exc:
                raise KumaUnavailableError(
                    "The local Ollama stream was interrupted."
                ) from exc

            return tool_calls, "".join(content_parts)
        finally:
            response.close()

    def _run_cloud_answer(
        self,
        provider: str,
        model_name: str,
        user,
        workspace: Workspace,
        history: list[dict],
        system_prompt: str,
        chat: AssistantChat,
        tool_call_ids: list,
        usage_out: Optional[dict] = None,
    ) -> list[dict]:
        from pydantic_ai import Agent, RunContext, Tool
        from pydantic_ai.usage import UsageLimits

        model_type = self.get_model_type(provider)
        if not model_type.is_enabled(workspace):
            raise KumaConfigurationError(
                f"The {provider} provider is not configured for this workspace."
            )
        ai_model = model_type.get_ai_model(model_name, workspace)
        deps = KumaToolDeps(
            user=user,
            workspace=workspace,
            chat=chat,
            service=self,
            tool_call_ids=tool_call_ids,
        )

        def _list_databases(ctx: RunContext[KumaToolDeps]) -> str:
            """List the databases in the current workspace."""
            return ctx.deps.run_tool("list_databases", {})

        def _list_tables(
            ctx: RunContext[KumaToolDeps], database_id: Optional[int] = None
        ) -> str:
            """List tables in the workspace, optionally filtered by database."""
            return ctx.deps.run_tool(
                "list_tables",
                {"database_id": database_id} if database_id is not None else {},
            )

        def _list_fields(ctx: RunContext[KumaToolDeps], table_id: int) -> str:
            """List the fields of a table with their types."""
            return ctx.deps.run_tool("list_fields", {"table_id": table_id})

        def _list_views(ctx: RunContext[KumaToolDeps], table_id: int) -> str:
            """List the views of a table."""
            return ctx.deps.run_tool("list_views", {"table_id": table_id})

        def _list_rows(
            ctx: RunContext[KumaToolDeps],
            table_id: int,
            search: Optional[str] = None,
            page: Optional[int] = None,
            size: Optional[int] = None,
        ) -> str:
            """List or search rows of a table."""
            arguments = {"table_id": table_id}
            if search:
                arguments["search"] = search
            if page is not None:
                arguments["page"] = page
            if size is not None:
                arguments["size"] = size
            return ctx.deps.run_tool("list_rows", arguments)

        def _semantic_search_rows(
            ctx: RunContext[KumaToolDeps], query: str, limit: Optional[int] = None
        ) -> str:
            """Semantically search rows of the workspace tables."""
            arguments = {"query": query}
            if limit is not None:
                arguments["limit"] = limit
            return ctx.deps.run_tool("semantic_search_rows", arguments)

        def _remember_fact(ctx: RunContext[KumaToolDeps], content: str) -> str:
            """Save a durable fact in the shared workspace memory."""
            return ctx.deps.run_tool("remember_fact", {"content": content})

        def _search_documents(
            ctx: RunContext[KumaToolDeps], query: str, limit: Optional[int] = None
        ) -> str:
            """Semantically search the documents uploaded to the workspace."""
            arguments = {"query": query}
            if limit is not None:
                arguments["limit"] = limit
            return ctx.deps.run_tool("search_documents", arguments)

        def _create_rows(
            ctx: RunContext[KumaToolDeps], table_id: int, rows: list[dict]
        ) -> str:
            """Propose creating rows; the user must confirm in the interface."""
            return ctx.deps.run_tool(
                "create_rows", {"table_id": table_id, "rows": rows}
            )

        def _update_rows(
            ctx: RunContext[KumaToolDeps], table_id: int, rows: list[dict]
        ) -> str:
            """Propose updating rows; the user must confirm in the interface."""
            return ctx.deps.run_tool(
                "update_rows", {"table_id": table_id, "rows": rows}
            )

        def _create_fields(
            ctx: RunContext[KumaToolDeps], table_id: int, fields: list[dict]
        ) -> str:
            """Propose adding fields to a table; the user must confirm in the interface."""
            return ctx.deps.run_tool(
                "create_fields", {"table_id": table_id, "fields": fields}
            )

        def _create_view(
            ctx: RunContext[KumaToolDeps], table_id: int, name: str, type: str
        ) -> str:
            """Propose creating a view; the user must confirm in the interface."""
            return ctx.deps.run_tool(
                "create_view", {"table_id": table_id, "name": name, "type": type}
            )

        def _create_dashboard(ctx: RunContext[KumaToolDeps], name: str) -> str:
            """Propose creating a dashboard; the user must confirm in the interface."""
            return ctx.deps.run_tool("create_dashboard", {"name": name})

        def _create_database_schema(
            ctx: RunContext[KumaToolDeps], name: str, tables: list[dict]
        ) -> str:
            """Propose creating a database with tables and fields; the user must confirm in the interface."""
            return ctx.deps.run_tool(
                "create_database_schema", {"name": name, "tables": tables}
            )

        tools = [
            Tool(_list_databases, name="list_databases"),
            Tool(_list_tables, name="list_tables"),
            Tool(_list_fields, name="list_fields"),
            Tool(_list_views, name="list_views"),
            Tool(_list_rows, name="list_rows"),
            Tool(_semantic_search_rows, name="semantic_search_rows"),
            Tool(_remember_fact, name="remember_fact"),
            Tool(_search_documents, name="search_documents"),
            Tool(_create_rows, name="create_rows"),
            Tool(_update_rows, name="update_rows"),
            Tool(_create_fields, name="create_fields"),
            Tool(_create_view, name="create_view"),
            Tool(_create_dashboard, name="create_dashboard"),
            Tool(_create_database_schema, name="create_database_schema"),
        ]
        agent = Agent(
            ai_model,
            system_prompt=system_prompt,
            deps_type=KumaToolDeps,
            tools=tools,
        )
        if not history:
            raise KumaEmptyMessage()
        last_user = history[-1]["content"]
        previous = history[:-1]
        if previous:
            transcript = "\n".join(
                f"{'User' if item['role'] == 'user' else 'Assistant'}: "
                f"{item['content']}"
                for item in previous[-self.MAX_HISTORY_MESSAGES :]
            )
            prompt = f"Previous conversation:\n{transcript}\n\nUser: {last_user}"
        else:
            prompt = last_user
        usage_limits = UsageLimits(request_limit=8, tool_calls_limit=8)
        try:
            result = agent.run_sync(prompt, deps=deps, usage_limits=usage_limits)
        except KumaError:
            raise
        except Exception as exc:
            logger.info("Kuma cloud provider error (%s): %s", provider, exc)
            raise KumaProviderError("The model provider returned an error.") from exc
        answer = result.output if isinstance(result.output, str) else str(result.output)
        if not answer.strip():
            raise KumaProviderError("The model provider returned an empty response.")

        prompt_tokens = 0
        completion_tokens = 0
        try:
            result_usage = result.usage()
            for attr in ("input_tokens", "request_tokens"):
                value = getattr(result_usage, attr, None)
                if value:
                    prompt_tokens = max(0, int(value))
                    break
            for attr in ("output_tokens", "response_tokens"):
                value = getattr(result_usage, attr, None)
                if value:
                    completion_tokens = max(0, int(value))
                    break
        except Exception:
            logger.debug("Could not read cloud provider usage.", exc_info=True)
        if usage_out is not None:
            usage_out["prompt_tokens"] = prompt_tokens
            usage_out["completion_tokens"] = completion_tokens
        self._safe_record_usage(
            workspace,
            user,
            chat,
            f"{provider}:{model_name}",
            "cloud",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )
        return [{"type": "token", "content": answer}]

    def stream_answer(
        self,
        user,
        workspace: Workspace,
        history: list[dict],
        model: str,
        system_prompt: str,
        chat: Optional[AssistantChat] = None,
        should_cancel=None,
        tool_call_ids: Optional[list] = None,
        usage_out: Optional[dict] = None,
        operation: str = "answer",
    ):
        if tool_call_ids is None:
            tool_call_ids = []
        provider, model_name = self.parse_model_id(model)

        if provider != "ollama":
            if should_cancel is not None and should_cancel():
                raise KumaCancelledError()
            events = self._run_cloud_answer(
                provider,
                model_name,
                user,
                workspace,
                history,
                system_prompt,
                chat,
                tool_call_ids,
                usage_out=usage_out,
            )
            # Emit the recorded tool journal events, then the answer token.
            if chat is not None:
                calls = AssistantToolCall.objects.filter(id__in=tool_call_ids).order_by(
                    "id"
                )
                for tool_call in calls:
                    yield {"type": "tool", "status": "start", "name": tool_call.name}
                    if (
                        tool_call.requires_confirmation
                        and tool_call.status == AssistantToolCall.Status.PENDING
                    ):
                        yield {
                            "type": "action",
                            "action": self.serialize_tool_call(tool_call),
                        }
                    yield {
                        "type": "tool",
                        "status": "done",
                        "name": tool_call.name,
                        "run_id": tool_call.id,
                    }
            for event in events:
                yield event
            return

        host, _ = self.get_ollama_settings(workspace)
        messages = [{"role": "system", "content": system_prompt}] + history[
            -self.MAX_HISTORY_MESSAGES :
        ]
        tools_enabled = True
        usage_tracker: dict = {}
        for round_index in range(self.MAX_TOOL_ROUNDS + 1):
            if should_cancel is not None and should_cancel():
                raise KumaCancelledError()
            try:
                tool_calls, content = yield from self._stream_ollama_once(
                    host,
                    model_name,
                    messages,
                    tools=self.TOOL_DEFINITIONS if tools_enabled else None,
                    should_cancel=should_cancel,
                    usage_out=usage_tracker,
                )
            except KumaToolsUnsupportedError:
                if not tools_enabled:
                    raise
                tools_enabled = False
                continue

            if tool_calls:
                if round_index >= self.MAX_TOOL_ROUNDS:
                    raise KumaProviderError(
                        "The assistant exceeded the maximum number of tool calls."
                    )
                messages.append(
                    {
                        "role": "assistant",
                        "content": content or "",
                        "tool_calls": tool_calls,
                    }
                )
                for tool_call in tool_calls:
                    if should_cancel is not None and should_cancel():
                        raise KumaCancelledError()
                    function = tool_call.get("function") or {}
                    name = function.get("name") or ""
                    arguments = function.get("arguments") or {}
                    result, events = self.run_tool_call(
                        user,
                        workspace,
                        chat,
                        name,
                        arguments,
                        tool_call_ids=tool_call_ids,
                    )
                    for event in events:
                        yield event
                    result_json = json.dumps(result, ensure_ascii=False, default=str)
                    if len(result_json) > self.MAX_TOOL_RESULT_CHARS:
                        result_json = (
                            result_json[: self.MAX_TOOL_RESULT_CHARS]
                            + "... (truncated)"
                        )
                    messages.append(
                        {
                            "role": "tool",
                            "content": result_json,
                            "tool_name": name,
                        }
                    )
                continue

            if not content or not content.strip():
                raise KumaProviderError("Ollama returned an empty response.")
            prompt_tokens = usage_tracker.get("prompt_tokens", 0)
            completion_tokens = usage_tracker.get("completion_tokens", 0)
            if usage_out is not None:
                usage_out["prompt_tokens"] = prompt_tokens
                usage_out["completion_tokens"] = completion_tokens
            self._safe_record_usage(
                workspace,
                user,
                chat,
                model,
                operation,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )
            return

        raise KumaProviderError(
            "The assistant exceeded the maximum number of tool calls."
        )

    def generate_title(
        self,
        workspace: Workspace,
        model: str,
        user_message: str,
        answer: str,
        user=None,
        chat: Optional[AssistantChat] = None,
    ) -> str:
        fallback = " ".join((user_message or "").split())[:60] or "Untitled"
        if user is None and chat is not None:
            user = getattr(chat, "user", None)
        record_title_usage = user is not None or chat is not None
        provider, model_name = self.parse_model_id(model)
        title_prompt = (
            "Generate a concise title for this support chat conversation. "
            "Reply with only the title, 2 to 6 words, in the same language as the "
            "user's message, without quotes or final punctuation.\n\n"
            f"User: {user_message[:500]}\nAssistant: {answer[:800]}"
        )
        try:
            if provider == "ollama":
                host, _ = self.get_ollama_settings(workspace)
                response = requests.post(
                    f"{host}/api/chat",
                    json={
                        "model": model_name,
                        "stream": False,
                        "think": False,
                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    "You generate concise titles for support chat "
                                    "conversations. Reply with only the title."
                                ),
                            },
                            {"role": "user", "content": title_prompt},
                        ],
                        "options": {"num_predict": 24, "temperature": 0.2},
                    },
                    timeout=60,
                )
                if response.status_code != 200:
                    return fallback
                data = response.json()
                raw_title = (data.get("message") or {}).get("content", "") or ""
                if record_title_usage:
                    try:
                        title_prompt_tokens = max(
                            0, int(data.get("prompt_eval_count") or 0)
                        )
                    except (TypeError, ValueError):
                        title_prompt_tokens = 0
                    try:
                        title_completion_tokens = max(0, int(data.get("eval_count") or 0))
                    except (TypeError, ValueError):
                        title_completion_tokens = 0
                    self._safe_record_usage(
                        workspace,
                        user,
                        chat,
                        model,
                        "title",
                        prompt_tokens=title_prompt_tokens,
                        completion_tokens=title_completion_tokens,
                    )
            else:
                model_type = self.get_model_type(provider)
                if not model_type.is_enabled(workspace):
                    return fallback
                raw_title = (
                    model_type.prompt(
                        model_name,
                        title_prompt,
                        workspace=workspace,
                        temperature=0.2,
                    )
                    or ""
                )
                if record_title_usage:
                    self._safe_record_usage(
                        workspace, user, chat, model, "title"
                    )
            title = " ".join(str(raw_title).replace('"', " ").split()).strip(" .:-\t\n")
            title = re.sub(r"^(title|titre)\s*:\s*", "", title, flags=re.IGNORECASE)
            title = title[: self.TITLE_MAX_LENGTH].strip()
            return title or fallback
        except Exception:
            logger.debug("Kuma title generation failed.", exc_info=True)
            return fallback

    def start_stream(
        self,
        user,
        workspace: Workspace,
        chat: AssistantChat,
        content: str,
        model: Optional[str] = None,
    ) -> dict:
        content = (content or "").strip()
        if not content:
            raise KumaEmptyMessage()

        resolved_model = self.resolve_model(workspace, model or chat.model)
        human_message = AssistantChatMessage.objects.create(
            chat=chat, role=AssistantChatMessage.Role.HUMAN, content=content
        )
        if chat.model != resolved_model:
            chat.model = resolved_model
            chat.save(update_fields=["model", "updated_on"])

        history = [
            {
                "role": (
                    "user"
                    if message.role == AssistantChatMessage.Role.HUMAN
                    else "assistant"
                ),
                "content": message.content,
            }
            for message in chat.messages.all().order_by("id")
        ]
        return {
            "model": resolved_model,
            "human_message": human_message,
            "history": history,
            "regenerate": False,
        }

    def start_regenerate(
        self,
        user,
        workspace: Workspace,
        chat: AssistantChat,
        model: Optional[str] = None,
    ) -> dict:
        messages = list(chat.messages.all().order_by("id"))
        last_ai = None
        if messages and messages[-1].role == AssistantChatMessage.Role.AI:
            last_ai = messages[-1]
            messages = messages[:-1]
        last_human = None
        for message in reversed(messages):
            if message.role == AssistantChatMessage.Role.HUMAN:
                last_human = message
                break
        if last_human is None:
            raise KumaEmptyMessage()

        resolved_model = self.resolve_model(workspace, model or chat.model)
        if chat.model != resolved_model:
            chat.model = resolved_model
            chat.save(update_fields=["model", "updated_on"])

        history = [
            {
                "role": (
                    "user"
                    if message.role == AssistantChatMessage.Role.HUMAN
                    else "assistant"
                ),
                "content": message.content,
            }
            for message in messages
        ]
        return {
            "model": resolved_model,
            "human_message": last_human,
            "history": history,
            "regenerate": True,
            "replace_message_id": last_ai.id if last_ai else None,
        }

    def finalize_answer(
        self,
        workspace: Workspace,
        chat: AssistantChat,
        model: str,
        human_message: AssistantChatMessage,
        answer: str,
        replace_message_id: Optional[int] = None,
        tool_call_ids: Optional[list] = None,
    ) -> Tuple[AssistantChatMessage, AssistantChat]:
        with transaction.atomic():
            if replace_message_id:
                AssistantChatMessage.objects.filter(
                    id=replace_message_id, chat=chat, role=AssistantChatMessage.Role.AI
                ).delete()
            ai_message = AssistantChatMessage.objects.create(
                chat=chat, role=AssistantChatMessage.Role.AI, content=answer
            )
            if tool_call_ids:
                AssistantToolCall.objects.filter(
                    id__in=tool_call_ids, chat=chat
                ).update(message=ai_message)
            if not chat.title:
                chat.title = self.generate_title(
                    workspace,
                    model,
                    human_message.content,
                    answer,
                    user=getattr(chat, "user", None),
                    chat=chat,
                )[:255]
                chat.save(update_fields=["title", "updated_on"])
        chat.refresh_from_db()
        return ai_message, chat

    # ------------------------------------------------------------------
    # Feedback and cancellation
    # ------------------------------------------------------------------

    def set_feedback(
        self, user, chat_uuid, message_id: int, feedback: str
    ) -> AssistantChatMessage:
        chat = self.get_chat_for_user(user, chat_uuid)
        try:
            message = AssistantChatMessage.objects.get(
                id=message_id, chat=chat, role=AssistantChatMessage.Role.AI
            )
        except AssistantChatMessage.DoesNotExist as exc:
            raise KumaChatNotFound() from exc
        message.feedback = feedback if feedback in ("up", "down") else ""
        message.save(update_fields=["feedback"])
        return message

    def cancel_cache_key(self, chat: AssistantChat) -> str:
        return f"kuma_cancel_{chat.uuid}"

    def request_cancel(self, user, chat_uuid):
        chat = self.get_chat_for_user(user, chat_uuid)
        cache.set(self.cancel_cache_key(chat), True, timeout=120)
        return chat

    def clear_cancel(self, chat: AssistantChat):
        cache.delete(self.cancel_cache_key(chat))

    def should_cancel(self, chat: AssistantChat) -> bool:
        return bool(cache.get(self.cancel_cache_key(chat)))
