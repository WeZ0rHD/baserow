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
from baserow.core.assistant.memory import (
    KumaDocumentNotFound,
    KumaDocumentValidationError,
    KumaMemoryNotFound,
    KumaMemoryService,
    KumaMemoryValidationError,
)
from baserow.core.assistant.service import (
    KumaConfigurationError,
    KumaProviderError,
    KumaUnavailableError,
)
from baserow.core.exceptions import UserNotInWorkspace, WorkspaceDoesNotExist
from baserow.core.handler import CoreHandler

from .memory_serializers import (
    AssistantDocumentQuerySerializer,
    AssistantDocumentSerializer,
    AssistantDocumentUploadSerializer,
    AssistantMemoryCreateSerializer,
    AssistantMemoryQuerySerializer,
    AssistantMemorySerializer,
)
from .serializers import (
    ERROR_ASSISTANT_DOCUMENT_DOES_NOT_EXIST,
    ERROR_ASSISTANT_DOCUMENT_INVALID,
    ERROR_ASSISTANT_MEMORY_DOES_NOT_EXIST,
    ERROR_ASSISTANT_MEMORY_INVALID,
    ERROR_ASSISTANT_NO_MODEL,
    ERROR_ASSISTANT_PROVIDER_ERROR,
    ERROR_ASSISTANT_UNAVAILABLE,
)


class AssistantMemoryListView(APIView):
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
        operation_id="list_assistant_memory",
        description="Lists the shared assistant memory facts of a workspace.",
        responses={200: AssistantMemorySerializer(many=True)},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
        }
    )
    @validate_query_parameters(AssistantMemoryQuerySerializer, return_validated=True)
    def get(self, request, query_params):
        workspace = CoreHandler().get_workspace(query_params["workspace_id"])
        service = KumaMemoryService()
        service.check_access(request.user, workspace)
        memories = service.list_memories(workspace)
        return Response(AssistantMemorySerializer(memories, many=True).data)

    @extend_schema(
        tags=["Assistant"],
        operation_id="create_assistant_memory",
        description="Adds a shared memory fact to a workspace.",
        request=AssistantMemoryCreateSerializer,
        responses={200: AssistantMemorySerializer},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaMemoryValidationError: ERROR_ASSISTANT_MEMORY_INVALID,
        }
    )
    @validate_body(AssistantMemoryCreateSerializer)
    def post(self, request, data):
        workspace = CoreHandler().get_workspace(data["workspace_id"])
        service = KumaMemoryService()
        service.check_access(request.user, workspace)
        memory = service.add_memory(
            workspace,
            request.user,
            data.get("content", ""),
            source="manual",
        )
        return Response(AssistantMemorySerializer(memory).data)


class AssistantMemoryView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Assistant"],
        operation_id="delete_assistant_memory",
        description="Deletes a shared assistant memory fact.",
        responses={204: None},
    )
    @map_exceptions(
        {
            KumaMemoryNotFound: ERROR_ASSISTANT_MEMORY_DOES_NOT_EXIST,
        }
    )
    def delete(self, request, memory_id):
        KumaMemoryService().delete_memory_for_user(request.user, memory_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssistantDocumentsView(APIView):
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
        operation_id="list_assistant_documents",
        description="Lists the text documents indexed for the assistant.",
        responses={200: AssistantDocumentSerializer(many=True)},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
        }
    )
    @validate_query_parameters(
        AssistantDocumentQuerySerializer, return_validated=True
    )
    def get(self, request, query_params):
        workspace = CoreHandler().get_workspace(query_params["workspace_id"])
        service = KumaMemoryService()
        service.check_access(request.user, workspace)
        documents = service.list_documents(workspace)
        return Response(AssistantDocumentSerializer(documents, many=True).data)

    @extend_schema(
        tags=["Assistant"],
        operation_id="upload_assistant_document",
        description=(
            "Uploads a text document (.txt, .md, .markdown, .csv, .json, .log) "
            "and indexes its chunks in pgvector for the assistant document search."
        ),
        request=AssistantDocumentUploadSerializer,
        responses={200: AssistantDocumentSerializer},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaDocumentValidationError: ERROR_ASSISTANT_DOCUMENT_INVALID,
            KumaUnavailableError: ERROR_ASSISTANT_UNAVAILABLE,
            KumaConfigurationError: ERROR_ASSISTANT_NO_MODEL,
            KumaProviderError: ERROR_ASSISTANT_PROVIDER_ERROR,
        }
    )
    def post(self, request):
        raw_workspace_id = request.data.get("workspace_id")
        try:
            workspace_id = int(raw_workspace_id)
        except (TypeError, ValueError) as exc:
            raise KumaDocumentValidationError(
                "The workspace id is required."
            ) from exc
        workspace = CoreHandler().get_workspace(workspace_id)
        service = KumaMemoryService()
        service.check_access(request.user, workspace)
        upload = request.FILES.get("file")
        if upload is None:
            raise KumaDocumentValidationError("A text file is required.")
        if (
            upload.size is not None
            and upload.size > KumaMemoryService.MAX_UPLOAD_BYTES
        ):
            raise KumaDocumentValidationError(
                "The uploaded file is too large (maximum 300 KB)."
            )
        try:
            raw = upload.read()
        except Exception as exc:
            raise KumaDocumentValidationError(
                "The uploaded file could not be read."
            ) from exc
        name, content = service.decode_document_upload(upload.name or "", raw)
        document = service.add_document(workspace, request.user, name, content)
        return Response(AssistantDocumentSerializer(document).data)


class AssistantDocumentView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Assistant"],
        operation_id="delete_assistant_document",
        description="Deletes an indexed assistant document and its chunks.",
        responses={204: None},
    )
    @map_exceptions(
        {
            KumaDocumentNotFound: ERROR_ASSISTANT_DOCUMENT_DOES_NOT_EXIST,
        }
    )
    def delete(self, request, document_id):
        KumaMemoryService().delete_document_for_user(request.user, document_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
