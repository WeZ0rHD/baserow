from typing import Iterable, List

from django.conf import settings

import requests

from baserow.core.exceptions import UserNotInWorkspace
from baserow.core.models import (
    AssistantChat,
    AssistantChatMessage,
    Workspace,
    WorkspaceUser,
)


class KumaError(Exception):
    """Base error raised by the Kuma assistant."""


class KumaConfigurationError(KumaError):
    """Raised when no Ollama model is available."""


class KumaUnavailableError(KumaError):
    """Raised when the local Ollama server cannot be reached."""


class KumaProviderError(KumaError):
    """Raised when Ollama returns an invalid or error response."""


class KumaChatNotFound(KumaError):
    """Raised when a chat does not exist for the user and workspace."""


class KumaEmptyMessage(KumaError):
    """Raised when trying to send an empty message."""


class KumaService:
    """
    Minimal assistant chat service backed by a local Ollama instance.

    The settings are read from the workspace generative AI settings first
    (`ollama.host` and `ollama.models`), then from the environment variables
    `BASEROW_OLLAMA_HOST` and `BASEROW_OLLAMA_MODELS`. When no host is
    configured the local default `http://127.0.0.1:11434` is used.
    """

    DEFAULT_OLLAMA_HOST = "http://127.0.0.1:11434"
    SYSTEM_PROMPT = (
        "You are Kuma, the AI assistant embedded in Baserow. You help users with "
        "their workspace, databases, tables, and applications. Give concise, "
        "accurate and actionable answers. If you are not sure, say so."
    )
    MAX_HISTORY_MESSAGES = 40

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

    def get_model(self, host: str, models: List[str]) -> str:
        if models:
            return models[0]
        try:
            response = requests.get(f"{host}/api/tags", timeout=10)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise KumaUnavailableError(
                "The local Ollama server could not be reached."
            ) from exc

        names = [model.get("name") for model in data.get("models", [])]
        names = [name for name in names if name]
        if not names:
            raise KumaConfigurationError("No Ollama model is installed.")
        return names[0]

    def chat_with_ollama(self, workspace: Workspace, history: list[dict]) -> str:
        host, models = self.get_ollama_settings(workspace)
        model = self.get_model(host, models)
        messages = [{"role": "system", "content": self.SYSTEM_PROMPT}] + history[
            -self.MAX_HISTORY_MESSAGES :
        ]
        try:
            response = requests.post(
                f"{host}/api/chat",
                json={"model": model, "messages": messages, "stream": False},
                timeout=120,
            )
        except requests.RequestException as exc:
            raise KumaUnavailableError(
                "The local Ollama server could not be reached."
            ) from exc

        if response.status_code != 200:
            raise KumaProviderError(
                f"Ollama returned an error ({response.status_code})."
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise KumaProviderError("Ollama returned an invalid response.") from exc

        content = (data.get("message") or {}).get("content", "")
        if not content or not content.strip():
            raise KumaProviderError("Ollama returned an empty response.")
        return content.strip()

    def send_message(
        self, user, workspace: Workspace, chat: AssistantChat, content: str
    ) -> tuple[AssistantChatMessage, AssistantChatMessage]:
        content = (content or "").strip()
        if not content:
            raise KumaEmptyMessage()

        human_message = AssistantChatMessage.objects.create(
            chat=chat, role=AssistantChatMessage.Role.HUMAN, content=content
        )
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
        answer = self.chat_with_ollama(workspace, history)
        ai_message = AssistantChatMessage.objects.create(
            chat=chat, role=AssistantChatMessage.Role.AI, content=answer
        )

        if not chat.title:
            chat.title = content[:60]
            chat.save(update_fields=["title", "updated_on"])

        return ai_message, human_message
