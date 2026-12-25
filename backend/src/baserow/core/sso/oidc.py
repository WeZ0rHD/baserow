from urllib.parse import urlencode

from django.conf import settings

import requests
from requests.exceptions import RequestException

import advocate
from advocate.exceptions import UnacceptableAddressException


class OIDCError(Exception):
    """Raised when the OIDC flow fails."""


class OIDCService:
    def __init__(self, configuration):
        """
        :param configuration: The `WorkspaceSSOConfiguration` to use.
        """

        self.configuration = configuration

    def get_authorization_url(self, redirect_uri: str, state: str) -> str:
        """
        Builds the authorization URL the user must be redirected to in order to
        start the OIDC login flow.
        """

        params = urlencode(
            {
                "response_type": "code",
                "client_id": self.configuration.client_id,
                "redirect_uri": redirect_uri,
                "scope": self.configuration.scopes,
                "state": state,
            }
        )
        return f"{self.configuration.authorization_endpoint}?{params}"

    def _request(self, method: str, url: str, **kwargs) -> dict:
        if getattr(settings, "BASEROW_OIDC_ALLOW_PRIVATE_ADDRESSES", False):
            # Self-hosted identity providers (local Dex, Keycloak, etc.) may live
            # on a private address. This is an explicit opt-in setting.
            try:
                response = getattr(requests, method)(url, timeout=30, **kwargs)
            except (RequestException, ConnectionError):
                raise OIDCError("The identity provider could not be reached.")
        else:
            try:
                response = getattr(advocate, method)(url, timeout=30, **kwargs)
            except (RequestException, UnacceptableAddressException, ConnectionError):
                raise OIDCError("The identity provider could not be reached.")

        if not response.ok:
            raise OIDCError("The identity provider returned an error.")

        try:
            return response.json()
        except ValueError:
            raise OIDCError("The identity provider returned an invalid response.")

    def exchange_code(self, code: str, redirect_uri: str) -> dict:
        """
        Exchanges the authorization code received from the identity provider
        against access tokens.
        """

        tokens = self._request(
            "post",
            self.configuration.token_endpoint,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": self.configuration.client_id,
                "client_secret": self.configuration.client_secret,
            },
        )
        if "access_token" not in tokens:
            raise OIDCError("The identity provider did not return an access token.")
        return tokens

    def get_user_info(self, access_token: str) -> dict:
        """
        Fetches the user information from the userinfo endpoint of the identity
        provider.
        """

        data = self._request(
            "get",
            self.configuration.userinfo_endpoint,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        email = data.get("email")
        if not email:
            raise OIDCError("The identity provider did not return an email.")
        return {
            "email": email,
            "name": data.get("name") or data.get("preferred_username") or email,
        }
