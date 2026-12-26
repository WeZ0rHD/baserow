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
from baserow.core.assistant.schedules import (
    KumaScheduleNotFound,
    KumaScheduleService,
    KumaScheduleValidationError,
)
from baserow.core.exceptions import UserNotInWorkspace, WorkspaceDoesNotExist
from baserow.core.handler import CoreHandler

from .schedule_serializers import (
    AssistantScheduleCreateSerializer,
    AssistantScheduleListQuerySerializer,
    AssistantScheduleSerializer,
    AssistantScheduleUpdateSerializer,
)
from .serializers import (
    ERROR_ASSISTANT_SCHEDULE_DOES_NOT_EXIST,
    ERROR_ASSISTANT_SCHEDULE_INVALID,
)


class AssistantSchedulesView(APIView):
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
        operation_id="list_assistant_schedules",
        description=(
            "Lists the assistant schedules of the current user in a workspace."
        ),
        responses={200: AssistantScheduleSerializer(many=True)},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
        }
    )
    @validate_query_parameters(
        AssistantScheduleListQuerySerializer, return_validated=True
    )
    def get(self, request, query_params):
        workspace = CoreHandler().get_workspace(query_params["workspace_id"])
        schedules = KumaScheduleService().list_schedules(request.user, workspace)
        return Response(AssistantScheduleSerializer(schedules, many=True).data)

    @extend_schema(
        tags=["Assistant"],
        operation_id="create_assistant_schedule",
        description="Creates a new assistant schedule in a workspace.",
        request=AssistantScheduleCreateSerializer,
        responses={200: AssistantScheduleSerializer},
    )
    @map_exceptions(
        {
            WorkspaceDoesNotExist: ERROR_GROUP_DOES_NOT_EXIST,
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaScheduleValidationError: ERROR_ASSISTANT_SCHEDULE_INVALID,
        }
    )
    @validate_body(AssistantScheduleCreateSerializer)
    def post(self, request, data):
        workspace = CoreHandler().get_workspace(data["workspace_id"])
        schedule = KumaScheduleService().create_schedule(
            request.user, workspace, data
        )
        return Response(AssistantScheduleSerializer(schedule).data)


class AssistantScheduleView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Assistant"],
        operation_id="update_assistant_schedule",
        description="Updates an assistant schedule.",
        request=AssistantScheduleUpdateSerializer,
        responses={200: AssistantScheduleSerializer},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaScheduleNotFound: ERROR_ASSISTANT_SCHEDULE_DOES_NOT_EXIST,
            KumaScheduleValidationError: ERROR_ASSISTANT_SCHEDULE_INVALID,
        }
    )
    @validate_body(AssistantScheduleUpdateSerializer)
    def patch(self, request, schedule_id, data):
        schedule = KumaScheduleService().update_schedule(
            request.user, schedule_id, data
        )
        return Response(AssistantScheduleSerializer(schedule).data)

    @extend_schema(
        tags=["Assistant"],
        operation_id="delete_assistant_schedule",
        description="Deletes an assistant schedule.",
        responses={204: None},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaScheduleNotFound: ERROR_ASSISTANT_SCHEDULE_DOES_NOT_EXIST,
        }
    )
    def delete(self, request, schedule_id):
        KumaScheduleService().delete_schedule(request.user, schedule_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssistantScheduleRunView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Assistant"],
        operation_id="run_assistant_schedule",
        description="Runs an assistant schedule immediately.",
        request=None,
        responses={200: AssistantScheduleSerializer},
    )
    @map_exceptions(
        {
            UserNotInWorkspace: ERROR_USER_NOT_IN_GROUP,
            KumaScheduleNotFound: ERROR_ASSISTANT_SCHEDULE_DOES_NOT_EXIST,
        }
    )
    def post(self, request, schedule_id):
        service = KumaScheduleService()
        schedule = service.get_schedule_for_user(request.user, schedule_id)
        schedule = service.run_schedule(schedule)
        return Response(AssistantScheduleSerializer(schedule).data)
