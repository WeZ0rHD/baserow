import secrets
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.core import signing

from baserow.core.sso.oidc import OIDCError, OIDCService

STATE_SALT = "baserow.app_auth.oidc"
STATE_MAX_AGE = 600


class AppOIDCError(Exception):
    """Base exception for the application user OIDC flow."""

    code = "auth_error"


class AppOIDCStateError(AppOIDCError):
    code = "invalid_state"


class AppOIDCProviderError(AppOIDCError):
    code = "provider_error"


class AppOIDCUserError(AppOIDCError):
    code = "user_error"


def append_query_params(url: str, params: dict) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    query.update(params)
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )


class OpenIdConnectAppAuthHandler:
    """
    Handles the OpenID Connect login flow for application users. The flow is
    stateless: the provider, the user source and the redirect URI are signed
    together in the state parameter that is sent back by the identity provider.
    """

    def build_authorization_url(
        self, provider, callback_uri: str, redirect_uri: str
    ) -> str:
        state = signing.dumps(
            {
                "provider_id": provider.id,
                "user_source_uid": provider.user_source.uid,
                "redirect_uri": redirect_uri,
                "nonce": secrets.token_urlsafe(16),
            },
            salt=STATE_SALT,
        )
        return OIDCService(provider).get_authorization_url(callback_uri, state)

    def complete_login(self, provider, code: str, state: str, callback_uri: str):
        try:
            data = signing.loads(state, salt=STATE_SALT, max_age=STATE_MAX_AGE)
        except signing.BadSignature as exc:
            raise AppOIDCStateError(
                "The sign-in state is invalid or has expired."
            ) from exc

        if (
            data.get("provider_id") != provider.id
            or data.get("user_source_uid") != provider.user_source.uid
        ):
            raise AppOIDCStateError("The sign-in state does not match the provider.")

        service = OIDCService(provider)
        try:
            tokens = service.exchange_code(code, callback_uri)
            user_info = service.get_user_info(tokens["access_token"])
        except OIDCError as exc:
            raise AppOIDCProviderError(str(exc)) from exc

        user_source = provider.user_source.specific
        try:
            user, _ = user_source.get_type().get_or_create_user(
                user_source,
                email=user_info["email"],
                name=user_info["name"],
            )
        except Exception as exc:
            raise AppOIDCUserError(str(exc)) from exc

        return user, data["redirect_uri"]
