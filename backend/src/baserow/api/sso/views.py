from drf_spectacular.openapi import OpenApiParameter, OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from baserow.api.decorators import (
    map_exceptions,
    validate_body,
    validate_query_parameters,
)
from baserow.api.schemas import get_error_schema
from baserow.api.user.serializers import log_in_user
from baserow.core.sso.handler import SSOError, SSOHandler

from .errors import ERROR_SSO_LOGIN_FAILED
from .serializers import SSOAuthorizeQuerySerializer, SSOCallbackSerializer


class SSOAuthorizeView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="workspace_id",
                location=OpenApiParameter.PATH,
                type=OpenApiTypes.INT,
                description="The id of the workspace.",
            ),
            OpenApiParameter(
                name="redirect_uri",
                location=OpenApiParameter.QUERY,
                type=OpenApiTypes.URI,
                description="The URI the identity provider redirects back to.",
            ),
        ],
        tags=["SSO"],
        operation_id="sso_authorize",
        description="Returns the authorization URL to start the OIDC single "
        "sign-on flow of the workspace.",
        responses={200: None, 400: get_error_schema(["ERROR_SSO_LOGIN_FAILED"])},
    )
    @map_exceptions({SSOError: ERROR_SSO_LOGIN_FAILED})
    @validate_query_parameters(SSOAuthorizeQuerySerializer, return_validated=True)
    def get(self, request, workspace_id: int, query_params):
        data = SSOHandler().get_authorization_url(
            workspace_id, query_params["redirect_uri"]
        )
        return Response(data)


class SSOCallbackView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        tags=["SSO"],
        operation_id="sso_callback",
        description="Completes the OIDC single sign-on flow and returns the "
        "session tokens of the authenticated user.",
        request=SSOCallbackSerializer,
        responses={200: None, 400: get_error_schema(["ERROR_SSO_LOGIN_FAILED"])},
    )
    @map_exceptions({SSOError: ERROR_SSO_LOGIN_FAILED})
    @validate_body(SSOCallbackSerializer)
    def post(self, request, data):
        user = SSOHandler().complete_login(
            data["code"], data["state"], data["redirect_uri"]
        )
        return Response(log_in_user(request, user))
