from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from baserow.api.decorators import map_exceptions
from baserow.api.schemas import get_error_schema
from baserow.contrib.dashboard.api.errors import ERROR_DASHBOARD_DOES_NOT_EXIST
from baserow.contrib.dashboard.data_sources.dispatch_context import (
    DashboardDispatchContext,
)
from baserow.contrib.dashboard.data_sources.handler import DashboardDataSourceHandler
from baserow.contrib.dashboard.exceptions import DashboardDoesNotExist
from baserow.contrib.dashboard.models import Dashboard
from baserow.contrib.dashboard.widgets.registries import widget_type_registry


class PublicDashboardView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="slug",
                location=OpenApiParameter.PATH,
                type=OpenApiTypes.STR,
                description="The slug of the publicly shared dashboard.",
            ),
        ],
        tags=["Dashboard"],
        operation_id="public_dashboard",
        description=(
            "Returns the publicly shared dashboard with its widgets and the "
            "dispatched data of their data sources."
        ),
        responses={
            200: None,
            404: get_error_schema(["ERROR_DASHBOARD_DOES_NOT_EXIST"]),
        },
    )
    @map_exceptions({DashboardDoesNotExist: ERROR_DASHBOARD_DOES_NOT_EXIST})
    def get(self, request, slug: str) -> Response:
        try:
            dashboard = Dashboard.objects.get(slug=slug, public=True)
        except Dashboard.DoesNotExist:
            raise DashboardDoesNotExist()

        widgets = dashboard.widget_set.all().order_by("order", "id")
        serialized_widgets = []

        branding = getattr(dashboard.workspace, "branding", None)
        logo = branding.logo if branding is not None else None

        for widget in widgets:
            specific = widget.specific
            widget_type = widget_type_registry.get_by_model(specific)
            serialized = {
                "id": widget.id,
                "type": widget_type.type,
                "title": widget.title,
                "description": widget.description,
                "order": str(widget.order),
            }
            chart_type = getattr(specific, "chart_type", None)
            if chart_type is not None:
                serialized["chart_type"] = chart_type

            data_source = getattr(specific, "data_source", None)
            if data_source is not None:
                try:
                    serialized["data"] = DashboardDataSourceHandler().dispatch_data_source(
                        data_source, DashboardDispatchContext(request)
                    )
                except Exception:
                    serialized["data"] = {"_error": True}
            serialized_widgets.append(serialized)

        from baserow.core.user_files.handler import UserFileHandler

        return Response(
            {
                "id": dashboard.id,
                "name": dashboard.name,
                "description": dashboard.description,
                "logo": (
                    {
                        "name": logo.name,
                        "url": UserFileHandler().get_user_file_url(logo),
                    }
                    if logo is not None
                    else None
                ),
                "widgets": serialized_widgets,
            }
        )
