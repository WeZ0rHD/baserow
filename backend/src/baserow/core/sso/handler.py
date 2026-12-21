import secrets
from typing import Dict

from django.contrib.auth import get_user_model
from django.core import signing

from baserow.core.models import WorkspaceSSOConfiguration, WorkspaceUser
from baserow.core.sso.oidc import OIDCService
from baserow.core.user.handler import UserHandler
from baserow.core.user.utils import generate_session_tokens_for_user

STATE_SALT = "baserow.sso.oidc"
STATE_MAX_AGE = 600  # seconds


class SSOError(Exception):
    """Raised when the single sign-on flow fails."""


class SSOHandler:
    def get_configuration(self, workspace_id: int) -> WorkspaceSSOConfiguration:
        """
        Returns the enabled SSO configuration of the workspace.
        """

        try:
            return WorkspaceSSOConfiguration.objects.select_related(
                "workspace"
            ).get(workspace_id=workspace_id, enabled=True)
        except WorkspaceSSOConfiguration.DoesNotExist:
            raise SSOError("The single sign-on is not enabled for this workspace.")

    def get_authorization_url(self, workspace_id: int, redirect_uri: str) -> Dict:
        """
        Returns the URL to redirect the user to in order to start the OIDC flow,
        together with the signed state that must be provided back on callback.
        """

        configuration = self.get_configuration(workspace_id)
        state = signing.dumps(
            {"workspace_id": workspace_id, "nonce": secrets.token_urlsafe(16)},
            salt=STATE_SALT,
        )
        authorization_url = OIDCService(configuration).get_authorization_url(
            redirect_uri, state
        )
        return {"authorization_url": authorization_url, "state": state}

    def complete_login(self, code: str, state: str, redirect_uri: str) -> Dict:
        """
        Completes the OIDC login flow: validates the state, exchanges the code,
        fetches the user info and returns new session tokens for the matching
        user.

        :param code: The authorization code returned by the identity provider.
        :param state: The signed state returned by `get_authorization_url`.
        :param redirect_uri: The redirect URI used for the authorization request.
        :raises SSOError: If the flow can't be completed.
        :return: The session tokens payload.
        """

        try:
            state_data = signing.loads(state, salt=STATE_SALT, max_age=STATE_MAX_AGE)
        except signing.BadSignature:
            raise SSOError("The state is invalid or has expired.")

        configuration = self.get_configuration(state_data["workspace_id"])
        service = OIDCService(configuration)
        tokens = service.exchange_code(code, redirect_uri)
        user_info = service.get_user_info(tokens["access_token"])

        User = get_user_model()
        user = User.objects.filter(email=user_info["email"]).first()
        if user is None:
            # Provision the user through the regular user creation flow, then add
            # them to the workspace the single sign-on was started from.
            user = UserHandler().create_user(
                name=user_info["name"],
                email=user_info["email"],
                password=secrets.token_urlsafe(32),
            )
            WorkspaceUser.objects.get_or_create(
                workspace=configuration.workspace,
                user=user,
                defaults={
                    "permissions": "MEMBER",
                    "order": WorkspaceUser.get_last_order(user),
                },
            )

        return generate_session_tokens_for_user(
            user, include_refresh_token=True, verified_email_claim="sso"
        )
