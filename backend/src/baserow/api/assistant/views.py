from drf_spectacular.openapi import OpenApiParameter, OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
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
    AssistantSendMessageSerializer,
)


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
    @validate_query_parameters(
        AssistantChatListQuerySerializer, return_validated=True
    )
    def get(self, request, query_params):
        workspace = CoreHandler().get_workspace(query_params["workspace_id"])
        chats = KumaService().list_chats(request.user, workspace).order_by(
            "-updated_on"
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
        description="Sends a message to the Kuma assistant and returns the answer.",
        request=AssistantSendMessageSerializer,
        responses={200: AssistantChatMessageSerializer(many=True)},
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
        chat = KumaService().get_chat_for_user(request.user, chat_uuid)
        ai_message, human_message = KumaService().send_message(
            request.user, chat.workspace, chat, data["message"]
        )
        chat.refresh_from_db()
        return Response(
            {
                "chat": AssistantChatSerializer(chat).data,
                "messages": AssistantChatMessageSerializer(
                    [human_message, ai_message], many=True
                ).data,
            }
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
