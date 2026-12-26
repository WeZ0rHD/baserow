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
    KumaChatNotFound,
    KumaConfigurationError,
    KumaEmptyMessage,
    KumaError,
    KumaProviderError,
    KumaService,
    KumaUnavailableError,
)
from baserow.core.exceptions import UserNotInWorkspace, WorkspaceDoesNotExist
from baserow.core.handler import CoreHandler

from .serializers import (
    ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
    ERROR_ASSISTANT_EMPTY_MESSAGE,
    ERROR_ASSISTANT_NO_MODEL,
    ERROR_ASSISTANT_PROVIDER_ERROR,
    ERROR_ASSISTANT_UNAVAILABLE,
    AssistantChatCreateSerializer,
    AssistantChatListQuerySerializer,
    AssistantChatMessageSerializer,
    AssistantChatSerializer,
    AssistantModelsQuerySerializer,
    AssistantSendMessageSerializer,
)


class EventStreamRenderer(BaseRenderer):
    media_type = "text/event-stream"
    format = "event-stream"
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


logger = logging.getLogger(__name__)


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
    service: KumaService, user, workspace, chat, stream_context: dict
):
    model = stream_context["model"]
    human_message = stream_context["human_message"]
    try:
        system_prompt = service.get_system_prompt(user, workspace)
        answer_parts: list[str] = []
        for event in service.stream_answer(
            user,
            workspace,
            stream_context["history"],
            model,
            system_prompt,
        ):
            if event.get("type") == "token":
                answer_parts.append(event.get("content") or "")
            yield _sse(event)

        answer = "".join(answer_parts).strip()
        if not answer:
            raise KumaProviderError("Ollama returned an empty response.")
        ai_message, chat = service.finalize_answer(
            workspace, chat, model, human_message, answer
        )
        yield _sse(
            {
                "type": "done",
                "chat": AssistantChatSerializer(chat).data,
                "messages": AssistantChatMessageSerializer(
                    [human_message, ai_message], many=True
                ).data,
            }
        )
    except KumaError as exc:
        logger.info("Kuma stream error: %s", exc)
        yield _sse({"type": "error", "code": _error_code_for(exc)})
    except Exception:
        logger.exception("Unexpected Kuma stream error.")
        yield _sse({"type": "error", "code": "ERROR_ASSISTANT_PROVIDER_ERROR"})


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
            "Lists the Ollama models available for the Kuma assistant of a workspace."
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
        description="Returns the assistant chat and its messages.",
        responses={200: AssistantChatMessageSerializer(many=True)},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
        }
    )
    def get(self, request, chat_uuid):
        chat = KumaService().get_chat_for_user(request.user, chat_uuid)
        messages = KumaService().list_messages(chat)
        return Response(
            {
                "chat": AssistantChatSerializer(chat).data,
                "messages": AssistantChatMessageSerializer(messages, many=True).data,
            }
        )

    @extend_schema(
        tags=["Assistant"],
        operation_id="send_assistant_message",
        description=(
            "Sends a message to the Kuma assistant and streams the answer as "
            "Server-Sent Events (token, tool, done and error events)."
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
        response = StreamingHttpResponse(
            _stream_assistant_events(
                service,
                request.user,
                chat.workspace,
                chat,
                stream_context,
            ),
            content_type="text/event-stream",
        )
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response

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
