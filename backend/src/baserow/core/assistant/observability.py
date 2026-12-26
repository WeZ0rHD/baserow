import json
import logging
from typing import Any, Optional

from django.db.models import Count, Sum
from django.utils import timezone

from baserow.core.models import (
    AssistantChat,
    AssistantChatMessage,
    AssistantUsage,
)

logger = logging.getLogger(__name__)

RECENT_USAGE_LIMIT = 20
MARKDOWN_ARGUMENTS_MAX_CHARS = 2000


def _as_token_count(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def _iso(value) -> Optional[str]:
    return value.isoformat() if value else None


def record_usage(
    workspace,
    user,
    chat,
    model: str,
    operation: str,
    prompt_tokens: Any = 0,
    completion_tokens: Any = 0,
) -> Optional[AssistantUsage]:
    """
    Records a token usage row for a Kuma operation. This helper is tolerant to
    errors: it never raises so that usage accounting cannot break an answer.
    """

    if workspace is None:
        return None
    prompt = _as_token_count(prompt_tokens)
    completion = _as_token_count(completion_tokens)
    user_value = user if getattr(user, "pk", None) is not None else None
    try:
        return AssistantUsage.objects.create(
            workspace=workspace,
            user=user_value,
            chat=chat,
            model=(model or "")[:191],
            operation=(operation or AssistantUsage.Operation.ANSWER)[:32],
            prompt_tokens=prompt,
            completion_tokens=completion,
            total_tokens=prompt + completion,
        )
    except Exception as exc:
        logger.warning("Could not record Kuma assistant usage: %s", exc)
        return None


def build_usage_summary(workspace) -> dict:
    """
    Builds the workspace usage summary consumed by `GET /api/assistant/usage/`.
    """

    queryset = AssistantUsage.objects.filter(workspace=workspace)
    aggregate = queryset.aggregate(
        requests=Count("id"),
        prompt_tokens=Sum("prompt_tokens"),
        completion_tokens=Sum("completion_tokens"),
        total_tokens=Sum("total_tokens"),
    )
    totals = {
        "requests": aggregate["requests"] or 0,
        "prompt_tokens": aggregate["prompt_tokens"] or 0,
        "completion_tokens": aggregate["completion_tokens"] or 0,
        "total_tokens": aggregate["total_tokens"] or 0,
    }

    model_rows = queryset.values("model").annotate(
        requests=Count("id"),
        prompt_tokens=Sum("prompt_tokens"),
        completion_tokens=Sum("completion_tokens"),
        total_tokens=Sum("total_tokens"),
    )
    by_model = sorted(
        [
            {
                "model": row["model"] or "",
                "requests": row["requests"] or 0,
                "prompt_tokens": row["prompt_tokens"] or 0,
                "completion_tokens": row["completion_tokens"] or 0,
                "total_tokens": row["total_tokens"] or 0,
            }
            for row in model_rows
        ],
        key=lambda item: (-item["total_tokens"], item["model"]),
    )

    recent_rows = queryset.select_related("chat").order_by("-created_on", "-id")[
        :RECENT_USAGE_LIMIT
    ]
    recent = [
        {
            "id": row.id,
            "model": row.model,
            "operation": row.operation,
            "prompt_tokens": row.prompt_tokens,
            "completion_tokens": row.completion_tokens,
            "total_tokens": row.total_tokens,
            "created_on": _iso(row.created_on),
            "chat_uuid": str(row.chat.uuid) if row.chat_id and row.chat else None,
        }
        for row in recent_rows
    ]

    return {"totals": totals, "by_model": by_model, "recent": recent}


def serialize_chat_export(chat: AssistantChat) -> dict:
    """
    Serializes a chat, its messages and its action journal for JSON export.
    """

    messages = chat.messages.all().order_by("id")
    tool_calls = chat.tool_calls.all().order_by("id")
    return {
        "chat": {
            "uuid": str(chat.uuid),
            "title": chat.title,
            "model": chat.model,
            "created_on": _iso(chat.created_on),
            "updated_on": _iso(chat.updated_on),
        },
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "feedback": message.feedback,
                "created_on": _iso(message.created_on),
            }
            for message in messages
        ],
        "tool_calls": [
            {
                "id": tool_call.id,
                "name": tool_call.name,
                "arguments": tool_call.arguments,
                "result": tool_call.result,
                "status": tool_call.status,
                "requires_confirmation": tool_call.requires_confirmation,
                "summary": tool_call.summary,
                "created_on": _iso(tool_call.created_on),
            }
            for tool_call in tool_calls
        ],
    }


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "\n... (truncated)"


def _json_block(value: Any, limit: int = MARKDOWN_ARGUMENTS_MAX_CHARS) -> str:
    try:
        dumped = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    except Exception:
        dumped = str(value)
    return _truncate(dumped, limit)


def build_chat_markdown(chat: AssistantChat, exported_on=None) -> str:
    """
    Builds a human-readable Markdown export of a chat and its actions.
    """

    exported_on = exported_on or timezone.now()
    title = chat.title or "Untitled"
    lines = [
        f"# {title}",
        "",
        f"- **Model:** {chat.model or 'Unknown'}",
        f"- **Created on:** {_iso(chat.created_on) or ''}",
        f"- **Updated on:** {_iso(chat.updated_on) or ''}",
        f"- **Exported on:** {_iso(exported_on) or ''}",
        "",
        "## Conversation",
        "",
    ]
    messages = list(chat.messages.all().order_by("id"))
    if not messages:
        lines.extend(["_No messages._", ""])
    for message in messages:
        role_label = (
            "Human"
            if message.role == AssistantChatMessage.Role.HUMAN
            else "Kuma"
        )
        lines.extend([f"### {role_label}", "", message.content or "", ""])
        if message.feedback:
            lines.extend([f"_Feedback: {message.feedback}_", ""])

    lines.extend(["## Actions", ""])
    tool_calls = list(chat.tool_calls.all().order_by("id"))
    if not tool_calls:
        lines.extend(["_No actions recorded._", ""])
    for index, tool_call in enumerate(tool_calls, start=1):
        lines.extend(
            [
                f"### {index}. {tool_call.name} ({tool_call.status})",
                "",
                f"- **Name:** {tool_call.name}",
                f"- **Status:** {tool_call.status}",
                f"- **Summary:** {tool_call.summary or '-'}",
                "- **Requires confirmation:** "
                f"{'yes' if tool_call.requires_confirmation else 'no'}",
                f"- **Created on:** {_iso(tool_call.created_on) or ''}",
                "",
                "**Arguments:**",
                "",
                "```json",
                _json_block(tool_call.arguments),
                "```",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def build_workspace_export(workspace, user, exported_on=None) -> dict:
    """
    Serializes all the chats of a user in a workspace for JSON export.
    """

    exported_on = exported_on or timezone.now()
    chats = AssistantChat.objects.filter(workspace=workspace, user=user).order_by(
        "created_on", "id"
    )
    return {
        "workspace_id": workspace.id,
        "exported_on": _iso(exported_on),
        "chats": [serialize_chat_export(chat) for chat in chats],
    }
