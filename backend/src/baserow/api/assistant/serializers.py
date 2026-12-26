from rest_framework import serializers
from rest_framework.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_404_NOT_FOUND,
    HTTP_502_BAD_GATEWAY,
    HTTP_503_SERVICE_UNAVAILABLE,
)

from baserow.core.models import (
    AssistantChat,
    AssistantChatMessage,
    AssistantToolCall,
)

ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST = (
    "ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST",
    HTTP_404_NOT_FOUND,
    "The requested assistant chat does not exist.",
)

ERROR_ASSISTANT_ACTION_DOES_NOT_EXIST = (
    "ERROR_ASSISTANT_ACTION_DOES_NOT_EXIST",
    HTTP_404_NOT_FOUND,
    "The requested assistant action does not exist.",
)

ERROR_ASSISTANT_ACTION_FAILED = (
    "ERROR_ASSISTANT_ACTION_FAILED",
    HTTP_400_BAD_REQUEST,
    "The assistant action could not be performed.",
)

ERROR_ASSISTANT_EMPTY_MESSAGE = (
    "ERROR_ASSISTANT_EMPTY_MESSAGE",
    HTTP_400_BAD_REQUEST,
    "The message cannot be empty.",
)

ERROR_ASSISTANT_UNAVAILABLE = (
    "ERROR_ASSISTANT_UNAVAILABLE",
    HTTP_503_SERVICE_UNAVAILABLE,
    "The assistant provider is unavailable.",
)

ERROR_ASSISTANT_NO_MODEL = (
    "ERROR_ASSISTANT_NO_MODEL",
    HTTP_400_BAD_REQUEST,
    "No assistant model is configured or installed.",
)

ERROR_ASSISTANT_PROVIDER_ERROR = (
    "ERROR_ASSISTANT_PROVIDER_ERROR",
    HTTP_502_BAD_GATEWAY,
    "The assistant provider returned an invalid response.",
)

ERROR_ASSISTANT_INVALID_EXPORT_FORMAT = (
    "ERROR_ASSISTANT_INVALID_EXPORT_FORMAT",
    HTTP_400_BAD_REQUEST,
    "The assistant export format must be 'md' or 'json'.",
)


class AssistantChatSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantChat
        fields = ("uuid", "title", "model", "created_on", "updated_on")


class AssistantChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantChatMessage
        fields = ("id", "role", "content", "feedback", "created_on")


class AssistantToolCallSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantToolCall
        fields = (
            "id",
            "message_id",
            "name",
            "arguments",
            "result",
            "status",
            "requires_confirmation",
            "summary",
            "created_on",
            "executed_on",
        )


class AssistantChatListQuerySerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()


class AssistantChatCreateSerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()
    title = serializers.CharField(
        required=False, allow_blank=True, max_length=255, default=""
    )


class AssistantModelsQuerySerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()


class AssistantSendMessageSerializer(serializers.Serializer):
    message = serializers.CharField(required=True, allow_blank=False)
    model = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=191,
        default=None,
    )

    def validate_message(self, value):
        if not value.strip():
            raise serializers.ValidationError("The message cannot be empty.")
        return value


class AssistantRegenerateSerializer(serializers.Serializer):
    model = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=191,
        default=None,
    )


class AssistantFeedbackSerializer(serializers.Serializer):
    feedback = serializers.ChoiceField(choices=["up", "down", ""], required=True)


class AssistantReindexSerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()


ERROR_ASSISTANT_SCHEDULE_DOES_NOT_EXIST = (
    "ERROR_ASSISTANT_SCHEDULE_DOES_NOT_EXIST",
    HTTP_404_NOT_FOUND,
    "The requested assistant schedule does not exist.",
)

ERROR_ASSISTANT_SCHEDULE_INVALID = (
    "ERROR_ASSISTANT_SCHEDULE_INVALID",
    HTTP_400_BAD_REQUEST,
    "The assistant schedule is invalid.",
)

ERROR_ASSISTANT_MEMORY_INVALID = (
    "ERROR_ASSISTANT_MEMORY_INVALID",
    HTTP_400_BAD_REQUEST,
    "The assistant memory content is invalid.",
)

ERROR_ASSISTANT_MEMORY_DOES_NOT_EXIST = (
    "ERROR_ASSISTANT_MEMORY_DOES_NOT_EXIST",
    HTTP_404_NOT_FOUND,
    "The requested assistant memory does not exist.",
)

ERROR_ASSISTANT_DOCUMENT_INVALID = (
    "ERROR_ASSISTANT_DOCUMENT_INVALID",
    HTTP_400_BAD_REQUEST,
    "The assistant document is invalid or unsupported.",
)

ERROR_ASSISTANT_DOCUMENT_DOES_NOT_EXIST = (
    "ERROR_ASSISTANT_DOCUMENT_DOES_NOT_EXIST",
    HTTP_404_NOT_FOUND,
    "The requested assistant document does not exist.",
)
