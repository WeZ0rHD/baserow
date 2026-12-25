from urllib.parse import urlsplit

from django.conf import settings
from django.core import signing
from django.http import HttpResponseRedirect

from drf_spectacular.openapi import OpenApiParameter, OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from baserow.api.auth_provider.errors import ERROR_AUTH_PROVIDER_DOES_NOT_EXIST
from baserow.api.decorators import map_exceptions
from baserow.api.user_sources.errors import (
    ERROR_USER_SOURCE_DOES_NOT_EXIST,
    ERROR_USER_SOURCE_IMPROPERLY_CONFIGURED,
)
from baserow.contrib.integrations.local_baserow.oidc_app_auth import (
    STATE_MAX_AGE,
    STATE_SALT,
    AppOIDCError,
    OpenIdConnectAppAuthHandler,
    append_query_params,
)
from baserow.core.app_auth_providers.handler import AppAuthProviderHandler
from baserow.core.app_auth_providers.registries import (
    app_auth_provider_type_registry,
)
from baserow.core.auth_provider.exceptions import AuthProviderModelNotFound
from baserow.core.user_sources.exceptions import (
    UserSourceDoesNotExist,
    UserSourceImproperlyConfigured,
)
from baserow.core.user_sources.handler import UserSourceHandler


def _get_oidc_provider(user_source, provider_id):
    provider_type = app_auth_provider_type_registry.get("openid_connect")
    provider = AppAuthProviderHandler.get_auth_provider_by_id(provider_id)
    if (
        provider.get_type().type != provider_type.type
        or provider.user_source_id != user_source.id
    ):
        raise AuthProviderModelNotFound()
    return provider


class OpenIdConnectAppAuthLoginView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="user_source_uid",
                location=OpenApiParameter.PATH,
                type=OpenApiTypes.STR,
                description="The uid of the user source.",
            ),
            OpenApiParameter(
                name="provider_id",
                location=OpenApiParameter.PATH,
                type=OpenApiTypes.INT,
                description="The id of the OIDC auth provider.",
            ),
            OpenApiParameter(
                name="redirect_uri",
                location=OpenApiParameter.QUERY,
                type=OpenApiTypes.URI,
                description="The URL the identity provider redirects the user to.",
            ),
        ],
        tags=["User sources"],
        operation_id="app_auth_oidc_login",
        description="Redirects the application user to the OIDC identity "
        "provider to start the sign-in flow.",
        responses={302: None},
        auth=[],
    )
    @map_exceptions(
        {
            UserSourceDoesNotExist: ERROR_USER_SOURCE_DOES_NOT_EXIST,
            AuthProviderModelNotFound: ERROR_AUTH_PROVIDER_DOES_NOT_EXIST,
            UserSourceImproperlyConfigured: ERROR_USER_SOURCE_IMPROPERLY_CONFIGURED,
        }
    )
    def get(self, request, user_source_uid: str, provider_id: int):
        user_source = UserSourceHandler().get_user_source_by_uid(
            user_source_uid=user_source_uid
        )
        provider = _get_oidc_provider(user_source, provider_id)

        if not user_source.get_type().is_configured(user_source) or not (
            provider.get_type().is_configured(provider)
        ):
            raise UserSourceImproperlyConfigured()

        application = user_source.application.specific
        default_urls = application.get_type().get_application_urls(application)
        redirect_uri = self._sanitize_redirect_uri(
            request.query_params.get("redirect_uri"), default_urls
        )

        callback_uri = provider.get_type().get_callback_url(provider)
        authorization_url = OpenIdConnectAppAuthHandler().build_authorization_url(
            provider, callback_uri, redirect_uri
        )
        return HttpResponseRedirect(authorization_url)

    def _sanitize_redirect_uri(self, requested_uri, allowed_urls):
        if requested_uri:
            parsed = urlsplit(requested_uri)
            if parsed.scheme in ("http", "https") and parsed.netloc:
                for allowed in allowed_urls:
                    if parsed.netloc == urlsplit(allowed).netloc:
                        return requested_uri
        if allowed_urls:
            return allowed_urls[0]
        return settings.PUBLIC_WEB_FRONTEND_URL


class OpenIdConnectAppAuthCallbackView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="user_source_uid",
                location=OpenApiParameter.PATH,
                type=OpenApiTypes.STR,
                description="The uid of the user source.",
            ),
            OpenApiParameter(
                name="code",
                location=OpenApiParameter.QUERY,
                type=OpenApiTypes.STR,
                description="The authorization code returned by the provider.",
            ),
            OpenApiParameter(
                name="state",
                location=OpenApiParameter.QUERY,
                type=OpenApiTypes.STR,
                description="The signed state returned by the provider.",
            ),
        ],
        tags=["User sources"],
        operation_id="app_auth_oidc_callback",
        description="Completes the OIDC sign-in flow and redirects the user to "
        "the application with a user source refresh token.",
        responses={302: None},
        auth=[],
    )
    @map_exceptions(
        {
            UserSourceDoesNotExist: ERROR_USER_SOURCE_DOES_NOT_EXIST,
            AuthProviderModelNotFound: ERROR_AUTH_PROVIDER_DOES_NOT_EXIST,
        }
    )
    def get(self, request, user_source_uid: str):
        user_source = UserSourceHandler().get_user_source_by_uid(
            user_source_uid=user_source_uid
        )
        code = request.query_params.get("code")
        state = request.query_params.get("state")

        if not code or not state:
            return Response(
                {"error": "invalid_request", "detail": "Missing code or state."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payload = signing.loads(state, salt=STATE_SALT, max_age=STATE_MAX_AGE)
        except signing.BadSignature:
            return Response(
                {"error": "invalid_state", "detail": "The state is invalid."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        provider = _get_oidc_provider(user_source, payload.get("provider_id"))
        callback_uri = provider.get_type().get_callback_url(provider)

        try:
            user, redirect_uri = OpenIdConnectAppAuthHandler().complete_login(
                provider, code, state, callback_uri
            )
        except AppOIDCError as exc:
            error_redirect_uri = payload.get("redirect_uri")
            if not error_redirect_uri:
                return Response(
                    {"error": exc.code, "detail": str(exc)},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            return HttpResponseRedirect(
                append_query_params(
                    error_redirect_uri,
                    {f"oidc_error__{user_source.id}": exc.code},
                )
            )

        refresh_token = user.get_refresh_token()
        return HttpResponseRedirect(
            append_query_params(
                redirect_uri,
                {f"user_source_oidc_token__{user_source.id}": str(refresh_token)},
            )
        )
