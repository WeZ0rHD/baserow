import json
import logging
import re
from typing import Any, Iterable, List, Optional, Tuple

from django.conf import settings

import requests

from baserow.core.exceptions import UserNotInWorkspace
from baserow.core.models import (
    AssistantChat,
    AssistantChatMessage,
    Workspace,
    WorkspaceUser,
)

logger = logging.getLogger(__name__)


class KumaError(Exception):
    """Base error raised by the Kuma assistant."""


class KumaConfigurationError(KumaError):
    """Raised when no Ollama model is available."""


class KumaUnavailableError(KumaError):
    """Raised when the local Ollama server cannot be reached."""


class KumaProviderError(KumaError):
    """Raised when Ollama returns an invalid or error response."""


class KumaToolsUnsupportedError(KumaProviderError):
    """Raised when the selected model does not support tool calling."""


class KumaChatNotFound(KumaError):
    """Raised when a chat does not exist for the user and workspace."""


class KumaEmptyMessage(KumaError):
    """Raised when trying to send an empty message."""


class KumaService:
    """
    Assistant chat service backed by a local Ollama instance.

    The settings are read from the workspace generative AI settings first
    (`ollama.host` and `ollama.models`), then from the environment variables
    `BASEROW_OLLAMA_HOST` and `BASEROW_OLLAMA_MODELS`. When no host is
    configured the local default `http://127.0.0.1:11434` is used.
    """

    DEFAULT_OLLAMA_HOST = "http://127.0.0.1:11434"
    MAX_HISTORY_MESSAGES = 40
    MAX_TOOL_RESULT_CHARS = 12000
    MAX_TOOL_ROUNDS = 4
    TITLE_MAX_LENGTH = 80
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
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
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

    def get_available_models(self, workspace: Workspace) -> List[str]:
        host, configured_models = self.get_ollama_settings(workspace)
        try:
            response = requests.get(f"{host}/api/tags", timeout=10)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise KumaUnavailableError(
                "The local Ollama server could not be reached."
            ) from exc

        installed_names = [
            model.get("name") for model in data.get("models", []) if model.get("name")
        ]
        if not installed_names:
            raise KumaConfigurationError("No Ollama model is installed.")

        # Put the workspace-configured models first while keeping the other
        # installed models available in the selector.
        ordered = [name for name in configured_models if name in installed_names]
        ordered += [name for name in installed_names if name not in ordered]
        return ordered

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
        return (
            "You are Kuma, the AI assistant embedded in Baserow. You help users "
            "understand and work with their workspace, databases, tables, fields, "
            "views and rows. Give concise, accurate and actionable answers. If you "
            "are not sure, say so.\n"
            f"Always answer in {language_name} (interface language code: {language}). "
            "If the user explicitly asks for another language, you may use it.\n"
            "You have read-only tools to inspect the current workspace. Use them "
            "whenever the user asks about existing databases, tables, fields, views "
            "or rows. Never invent table ids, field names or row values: rely on the "
            "tool results. You cannot modify data in this version.\n"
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
            return {"error": f"Unknown tool '{name}'."}
        except Exception as exc:
            logger.info("Kuma tool %s failed: %s", name, exc)
            return {"error": str(exc) or exc.__class__.__name__}

    def _stream_ollama_once(
        self,
        host: str,
        model: str,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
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
                        break
            except requests.RequestException as exc:
                raise KumaUnavailableError(
                    "The local Ollama stream was interrupted."
                ) from exc

            return tool_calls, "".join(content_parts)
        finally:
            response.close()

    def stream_answer(
        self,
        user,
        workspace: Workspace,
        history: list[dict],
        model: str,
        system_prompt: str,
    ):
        host, _ = self.get_ollama_settings(workspace)
        messages = [{"role": "system", "content": system_prompt}] + history[
            -self.MAX_HISTORY_MESSAGES :
        ]
        tools_enabled = True
        for round_index in range(self.MAX_TOOL_ROUNDS + 1):
            try:
                tool_calls, content = yield from self._stream_ollama_once(
                    host,
                    model,
                    messages,
                    tools=self.TOOL_DEFINITIONS if tools_enabled else None,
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
                    function = tool_call.get("function") or {}
                    name = function.get("name") or ""
                    arguments = function.get("arguments") or {}
                    yield {"type": "tool", "status": "start", "name": name}
                    result = self.execute_tool(user, workspace, name, arguments)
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
                    yield {"type": "tool", "status": "done", "name": name}
                continue

            if not content or not content.strip():
                raise KumaProviderError("Ollama returned an empty response.")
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
    ) -> str:
        fallback = " ".join((user_message or "").split())[:60] or "Untitled"
        host, _ = self.get_ollama_settings(workspace)
        try:
            response = requests.post(
                f"{host}/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "think": False,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You generate concise titles for support chat "
                                "conversations. Reply with only the title, 2 to 6 "
                                "words, in the same language as the user's message, "
                                "without quotes or final punctuation."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                f"User: {user_message[:500]}\nAssistant: {answer[:800]}"
                            ),
                        },
                    ],
                    "options": {"num_predict": 24, "temperature": 0.2},
                },
                timeout=60,
            )
            if response.status_code != 200:
                return fallback
            data = response.json()
            raw_title = (data.get("message") or {}).get("content", "") or ""
            title = " ".join(raw_title.replace('"', " ").split()).strip(" .:-\t\n")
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
        }

    def finalize_answer(
        self,
        workspace: Workspace,
        chat: AssistantChat,
        model: str,
        human_message: AssistantChatMessage,
        answer: str,
    ) -> Tuple[AssistantChatMessage, AssistantChat]:
        ai_message = AssistantChatMessage.objects.create(
            chat=chat, role=AssistantChatMessage.Role.AI, content=answer
        )
        if not chat.title:
            chat.title = self.generate_title(
                workspace, model, human_message.content, answer
            )[:255]
            chat.save(update_fields=["title", "updated_on"])
        chat.refresh_from_db()
        return ai_message, chat
