import json
import logging

from django.http import StreamingHttpResponse

from drf_spectacular.openapi import OpenApiParameter, OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from baserow.api.decorators import (
    map_exceptions,
    validate_body,
    validate_query_parameters,
)
from baserow.api.errors import ERROR_GROUP_DOES_NOT_EXIST, ERROR_USER_NOT_IN_GROUP
from baserow.core.assistant.service import (
    KumaActionError,
    KumaCancelledError,
    KumaChatNotFound,
    KumaConfigurationError,
    KumaEmptyMessage,
    KumaError,
    KumaProviderError,
    KumaService,
    KumaToolCallNotFound,
    KumaUnavailableError,
)
from baserow.core.exceptions import UserNotInWorkspace, WorkspaceDoesNotExist
from baserow.core.handler import CoreHandler
from baserow.core.models import AssistantToolCall

from .serializers import (
    ERROR_ASSISTANT_ACTION_DOES_NOT_EXIST,
    ERROR_ASSISTANT_ACTION_FAILED,
    ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
    ERROR_ASSISTANT_EMPTY_MESSAGE,
    ERROR_ASSISTANT_NO_MODEL,
    ERROR_ASSISTANT_PROVIDER_ERROR,
    ERROR_ASSISTANT_UNAVAILABLE,
    AssistantChatCreateSerializer,
    AssistantChatListQuerySerializer,
    AssistantChatMessageSerializer,
    AssistantChatSerializer,
    AssistantFeedbackSerializer,
    AssistantModelsQuerySerializer,
    AssistantRegenerateSerializer,
    AssistantReindexSerializer,
    AssistantSendMessageSerializer,
    AssistantToolCallSerializer,
)

logger = logging.getLogger(__name__)


class EventStreamRenderer(BaseRenderer):
    media_type = "text/event-stream"
    format = "event-stream"
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def _error_code_for(exc: Exception) -> str:
    if isinstance(exc, KumaUnavailableError):
        return "ERROR_ASSISTANT_UNAVAILABLE"
    if isinstance(exc, KumaConfigurationError):
        return "ERROR_ASSISTANT_NO_MODEL"
    if isinstance(exc, KumaEmptyMessage):
        return "ERROR_ASSISTANT_EMPTY_MESSAGE"
    if isinstance(exc, KumaChatNotFound):
        return "ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST"
    return "ERROR_ASSISTANT_PROVIDER_ERROR"


def _stream_assistant_events(
    service: KumaService,
    user,
    workspace,
    chat,
    stream_context: dict,
    tool_call_ids: list,
):
    model = stream_context["model"]
    human_message = stream_context["human_message"]
    regenerate = bool(stream_context.get("regenerate"))
    replace_message_id = stream_context.get("replace_message_id")
    try:
        system_prompt = service.get_system_prompt(user, workspace)
        answer_parts: list[str] = []
        usage: dict = {}
        for event in service.stream_answer(
            user,
            workspace,
            stream_context["history"],
            model,
            system_prompt,
            chat=chat,
            should_cancel=lambda: service.should_cancel(chat),
            tool_call_ids=tool_call_ids,
            usage_out=usage,
            operation="regenerate" if regenerate else "answer",
        ):
            if event.get("type") == "token":
                answer_parts.append(event.get("content") or "")
            yield _sse(event)

        answer = "".join(answer_parts).strip()
        if not answer:
            raise KumaProviderError("Ollama returned an empty response.")
        ai_message, chat = service.finalize_answer(
            workspace,
            chat,
            model,
            human_message,
            answer,
            replace_message_id=replace_message_id,
            tool_call_ids=tool_call_ids,
        )
        tool_calls = list(
            AssistantToolCall.objects.filter(id__in=tool_call_ids).order_by("id")
        )
        output_messages = [ai_message] if regenerate else [human_message, ai_message]
        done_payload = {
            "type": "done",
            "operation": "regenerate" if regenerate else "send",
            "chat": AssistantChatSerializer(chat).data,
            "messages": AssistantChatMessageSerializer(
                output_messages, many=True
            ).data,
            "tool_calls": AssistantToolCallSerializer(tool_calls, many=True).data,
        }
        if usage:
            done_payload["usage"] = {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("prompt_tokens", 0)
                + usage.get("completion_tokens", 0),
            }
        yield _sse(done_payload)
    except KumaCancelledError:
        yield _sse({"type": "cancelled"})
    except KumaError as exc:
        logger.info("Kuma stream error: %s", exc)
        yield _sse({"type": "error", "code": _error_code_for(exc)})
    except Exception:
        logger.exception("Unexpected Kuma stream error.")
        yield _sse({"type": "error", "code": "ERROR_ASSISTANT_PROVIDER_ERROR"})
    finally:
        service.clear_cancel(chat)


def _streaming_response(service, user, workspace, chat, stream_context):
    service.clear_cancel(chat)
    tool_call_ids: list[int] = []
    response = StreamingHttpResponse(
        _stream_assistant_events(
            service,
            user,
            workspace,
            chat,
            stream_context,
            tool_call_ids,
        ),
        content_type="text/event-stream",
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


class AssistantModelsView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="workspace_id",
                location=OpenApiParameter.QUERY,
                type=OpenApiTypes.INT,
                description="The workspace id.",
            )
        ],
        tags=["Assistant"],
        operation_id="list_assistant_models",
        description=(
            "Lists the models available for the Kuma assistant of a workspace "
            "(Ollama models and configured cloud providers)."
        ),
        responses={200: None},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaUnavailableError: ERROR_ASSISTANT_UNAVAILABLE,
            KumaConfigurationError: ERROR_ASSISTANT_NO_MODEL,
            KumaProviderError: ERROR_ASSISTANT_PROVIDER_ERROR,
        }
    )
    @validate_query_parameters(AssistantModelsQuerySerializer, return_validated=True)
    def get(self, request, query_params):
        workspace = CoreHandler().get_workspace(query_params["workspace_id"])
        service = KumaService()
        service.check_access(request.user, workspace)
        models = service.get_available_models(workspace)
        return Response({"models": models, "default_model": models[0]})


class AssistantChatsView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="workspace_id",
                location=OpenApiParameter.QUERY,
                type=OpenApiTypes.INT,
                description="The workspace id.",
            )
        ],
        tags=["Assistant"],
        operation_id="list_assistant_chats",
        description="Lists the assistant chats of the current user in a workspace.",
        responses={200: AssistantChatSerializer(many=True)},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
        }
    )
    @validate_query_parameters(AssistantChatListQuerySerializer, return_validated=True)
    def get(self, request, query_params):
        workspace = CoreHandler().get_workspace(query_params["workspace_id"])
        chats = (
            KumaService().list_chats(request.user, workspace).order_by("-updated_on")
        )
        return Response(AssistantChatSerializer(chats, many=True).data)

    @extend_schema(
        tags=["Assistant"],
        operation_id="create_assistant_chat",
        description="Creates a new assistant chat in a workspace.",
        request=AssistantChatCreateSerializer,
        responses={200: AssistantChatSerializer},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
        }
    )
    @validate_body(AssistantChatCreateSerializer)
    def post(self, request, data):
        workspace = CoreHandler().get_workspace(data["workspace_id"])
        chat = KumaService().create_chat(
            request.user, workspace, title=data.get("title", "")
        )
        return Response(AssistantChatSerializer(chat).data)


class AssistantChatView(APIView):
    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer, EventStreamRenderer)

    @extend_schema(
        tags=["Assistant"],
        operation_id="list_assistant_chat_messages",
        description="Returns the assistant chat, its messages and local tool journal.",
        responses={200: AssistantChatMessageSerializer(many=True)},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
        }
    )
    def get(self, request, chat_uuid):
        service = KumaService()
        chat = service.get_chat_for_user(request.user, chat_uuid)
        messages = service.list_messages(chat)
        tool_calls = service.list_tool_calls(chat)
        return Response(
            {
                "chat": AssistantChatSerializer(chat).data,
                "messages": AssistantChatMessageSerializer(messages, many=True).data,
                "tool_calls": AssistantToolCallSerializer(tool_calls, many=True).data,
            }
        )

    @extend_schema(
        tags=["Assistant"],
        operation_id="send_assistant_message",
        description=(
            "Sends a message to the Kuma assistant and streams the answer as "
            "Server-Sent Events (token, tool, action, done, cancelled and error "
            "events)."
        ),
        request=AssistantSendMessageSerializer,
        responses={200: OpenApiTypes.STR},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
            KumaEmptyMessage: ERROR_ASSISTANT_EMPTY_MESSAGE,
            KumaUnavailableError: ERROR_ASSISTANT_UNAVAILABLE,
            KumaConfigurationError: ERROR_ASSISTANT_NO_MODEL,
            KumaProviderError: ERROR_ASSISTANT_PROVIDER_ERROR,
        }
    )
    @validate_body(AssistantSendMessageSerializer)
    def post(self, request, chat_uuid, data):
        service = KumaService()
        chat = service.get_chat_for_user(request.user, chat_uuid)
        stream_context = service.start_stream(
            request.user,
            chat.workspace,
            chat,
            data["message"],
            model=data.get("model"),
        )
        return _streaming_response(
            service, request.user, chat.workspace, chat, stream_context
        )

    @extend_schema(
        tags=["Assistant"],
        operation_id="delete_assistant_chat",
        description="Deletes an assistant chat.",
        responses={204: None},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
        }
    )
    def delete(self, request, chat_uuid):
        KumaService().delete_chat(request.user, chat_uuid)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssistantRegenerateView(APIView):
    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer, EventStreamRenderer)

    @extend_schema(
        tags=["Assistant"],
        operation_id="regenerate_assistant_message",
        description=(
            "Regenerates the last Kuma answer and streams the new answer as "
            "Server-Sent Events."
        ),
        request=AssistantRegenerateSerializer,
        responses={200: OpenApiTypes.STR},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
            KumaEmptyMessage: ERROR_ASSISTANT_EMPTY_MESSAGE,
            KumaUnavailableError: ERROR_ASSISTANT_UNAVAILABLE,
            KumaConfigurationError: ERROR_ASSISTANT_NO_MODEL,
            KumaProviderError: ERROR_ASSISTANT_PROVIDER_ERROR,
        }
    )
    @validate_body(AssistantRegenerateSerializer)
    def post(self, request, chat_uuid, data):
        service = KumaService()
        chat = service.get_chat_for_user(request.user, chat_uuid)
        stream_context = service.start_regenerate(
            request.user,
            chat.workspace,
            chat,
            model=data.get("model"),
        )
        return _streaming_response(
            service, request.user, chat.workspace, chat, stream_context
        )


class AssistantActionView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Assistant"],
        operation_id="manage_assistant_action",
        description=(
            "Confirms, rejects or undoes a proposed Kuma write action "
            "(action = confirm | reject | undo)."
        ),
        request=None,
        responses={200: AssistantToolCallSerializer},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
            KumaToolCallNotFound: ERROR_ASSISTANT_ACTION_DOES_NOT_EXIST,
            KumaActionError: ERROR_ASSISTANT_ACTION_FAILED,
        }
    )
    def post(self, request, chat_uuid, tool_call_id, action):
        service = KumaService()
        if action == "confirm":
            tool_call = service.confirm_tool_call(request.user, chat_uuid, tool_call_id)
        elif action == "reject":
            tool_call = service.reject_tool_call(request.user, chat_uuid, tool_call_id)
        elif action == "undo":
            tool_call = service.undo_tool_call(request.user, chat_uuid, tool_call_id)
        else:
            raise KumaToolCallNotFound()
        return Response(AssistantToolCallSerializer(tool_call).data)


class AssistantCancelView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Assistant"],
        operation_id="cancel_assistant_message",
        description="Requests cancellation of the current Kuma answer.",
        request=None,
        responses={204: None},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
        }
    )
    def post(self, request, chat_uuid):
        KumaService().request_cancel(request.user, chat_uuid)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssistantFeedbackView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Assistant"],
        operation_id="submit_assistant_feedback",
        description="Sets the up/down feedback of an assistant message.",
        request=AssistantFeedbackSerializer,
        responses={200: AssistantChatMessageSerializer},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
        }
    )
    @validate_body(AssistantFeedbackSerializer)
    def post(self, request, chat_uuid, message_id, data):
        message = KumaService().set_feedback(
            request.user, chat_uuid, message_id, data["feedback"]
        )
        return Response(AssistantChatMessageSerializer(message).data)


class AssistantReindexView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Assistant"],
        operation_id="reindex_assistant_workspace",
        description="Rebuilds the pgvector semantic index of the workspace rows.",
        request=AssistantReindexSerializer,
        responses={200: None},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaUnavailableError: ERROR_ASSISTANT_UNAVAILABLE,
            KumaConfigurationError: ERROR_ASSISTANT_NO_MODEL,
            KumaProviderError: ERROR_ASSISTANT_PROVIDER_ERROR,
        }
    )
    @validate_body(AssistantReindexSerializer)
    def post(self, request, data):
        workspace = CoreHandler().get_workspace(data["workspace_id"])
        service = KumaService()
        service.check_access(request.user, workspace)
        indexed = service.ensure_workspace_index(request.user, workspace, force=True)
        return Response({"indexed": indexed})
