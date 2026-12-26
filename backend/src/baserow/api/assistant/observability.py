import json

from django.http import HttpResponse
from django.utils import timezone

from drf_spectacular.openapi import OpenApiParameter, OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from baserow.api.decorators import map_exceptions, validate_query_parameters
from baserow.api.errors import ERROR_GROUP_DOES_NOT_EXIST, ERROR_USER_NOT_IN_GROUP
from baserow.core.assistant.observability import (
    build_chat_markdown,
    build_usage_summary,
    build_workspace_export,
    serialize_chat_export,
)
from baserow.core.assistant.service import KumaChatNotFound, KumaService
from baserow.core.exceptions import UserNotInWorkspace, WorkspaceDoesNotExist
from baserow.core.handler import CoreHandler

from .serializers import (
    ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
    ERROR_ASSISTANT_INVALID_EXPORT_FORMAT,
    AssistantChatListQuerySerializer,
)


class InvalidExportFormat(Exception):
    """Raised when a chat export format is not supported."""


class ExportContentNegotiation(DefaultContentNegotiation):
    """
    Ignores the `format` query parameter so that DRF content negotiation does
    not treat the export format (`md` or `json`) as a renderer override.
    """

    def select_renderer(self, request, renderers, format_suffix=None):
        renderer = renderers[0]
        return renderer, renderer.media_type


def _attachment_response(
    content: str, content_type: str, filename: str
) -> HttpResponse:
    response = HttpResponse(content, content_type=content_type)
    response["Content-Type"] = content_type
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _chat_export_filename(chat, extension: str) -> str:
    return f"kuma-{str(chat.uuid)[:8]}.{extension}"


class AssistantUsageView(APIView):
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
        operation_id="get_assistant_usage",
        description=(
            "Returns the Kuma token usage summary of a workspace (totals, usage "
            "by model and the 20 most recent usage records)."
        ),
        responses={200: None},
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
        KumaService().check_access(request.user, workspace)
        return Response(build_usage_summary(workspace))


class AssistantChatExportView(APIView):
    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)
    content_negotiation_class = ExportContentNegotiation

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="format",
                location=OpenApiParameter.QUERY,
                type=OpenApiTypes.STR,
                description="The export format: 'md' (default) or 'json'.",
            )
        ],
        tags=["Assistant"],
        operation_id="export_assistant_chat",
        description=(
            "Exports a Kuma assistant chat and its action journal as a Markdown "
            "or JSON file attachment."
        ),
        responses={200: OpenApiTypes.STR},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaChatNotFound: ERROR_ASSISTANT_CHAT_DOES_NOT_EXIST,
            InvalidExportFormat: ERROR_ASSISTANT_INVALID_EXPORT_FORMAT,
        }
    )
    def get(self, request, chat_uuid):
        chat = KumaService().get_chat_for_user(request.user, chat_uuid)
        export_format = (request.query_params.get("format") or "md").strip().lower()
        if export_format not in ("md", "json"):
            raise InvalidExportFormat()
        exported_on = timezone.now()
        if export_format == "json":
            export = serialize_chat_export(chat)
            export["exported_on"] = exported_on.isoformat()
            content = json.dumps(export, ensure_ascii=False, default=str)
            return _attachment_response(
                content, "application/json", _chat_export_filename(chat, "json")
            )
        content = build_chat_markdown(chat, exported_on=exported_on)
        return _attachment_response(
            content,
            "text/markdown; charset=utf-8",
            _chat_export_filename(chat, "md"),
        )


class AssistantWorkspaceExportView(APIView):
    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)
    content_negotiation_class = ExportContentNegotiation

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
        operation_id="export_assistant_workspace",
        description=(
            "Exports all the Kuma assistant chats of the current user in a "
            "workspace as a JSON file attachment."
        ),
        responses={200: OpenApiTypes.STR},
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
        KumaService().check_access(request.user, workspace)
        export = build_workspace_export(workspace, request.user)
        content = json.dumps(export, ensure_ascii=False, default=str)
        return _attachment_response(
            content,
            "application/json",
            f"kuma-workspace-{workspace.id}-export.json",
        )
