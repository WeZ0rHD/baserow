from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.urls import reverse

import pytest

from baserow.contrib.integrations.local_baserow.models import (
    OpenIdConnectAppAuthProvider,
)
from baserow.core.sso.oidc import OIDCService
from baserow.core.user_sources.constants import EMAIL_CLAIM, USER_SOURCE_CLAIM
from baserow.core.user_sources.jwt_token import UserSourceToken

PROVIDER_DATA = {
    "name": "Company SSO",
    "authorization_endpoint": "https://idp.example.com/authorize",
    "token_endpoint": "https://idp.example.com/token",
    "userinfo_endpoint": "https://idp.example.com/userinfo",
    "client_id": "client-id",
    "client_secret": "client-secret",
    "scopes": "openid email profile",
}


def _create_provider(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    application = data_fixture.create_builder_application(
        user=user, workspace=workspace
    )
    integration = data_fixture.create_local_baserow_integration(
        user=user, application=application
    )
    user_source = data_fixture.create_local_baserow_table_user_source(
        user=user, application=application, integration=integration
    )
    provider = data_fixture.create_app_auth_provider(
        OpenIdConnectAppAuthProvider, user_source=user_source, **PROVIDER_DATA
    )
    return user, application, user_source, provider


@pytest.mark.django_db
def test_create_oidc_app_auth_provider_with_api(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    workspace = data_fixture.create_workspace(user=user)
    application = data_fixture.create_builder_application(
        user=user, workspace=workspace
    )
    integration = data_fixture.create_local_baserow_integration(
        application=application
    )
    user_source = data_fixture.create_local_baserow_table_user_source(
        user=user, application=application, integration=integration
    )

    url = reverse("api:user_sources:item", kwargs={"user_source_id": user_source.id})
    response = api_client.patch(
        url,
        {"auth_providers": [{"type": "openid_connect", **PROVIDER_DATA}]},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    response_json = response.json()
    assert len(response_json["auth_providers"]) == 1
    provider_json = response_json["auth_providers"][0]
    assert provider_json["type"] == "openid_connect"
    assert provider_json["name"] == "Company SSO"
    assert provider_json["authorization_endpoint"] == PROVIDER_DATA[
        "authorization_endpoint"
    ]
    assert "client_secret" not in provider_json
    assert OpenIdConnectAppAuthProvider.objects.count() == 1

    # Updating without a client secret keeps the existing one.
    response = api_client.patch(
        url,
        {
            "auth_providers": [
                {
                    "type": "openid_connect",
                    **PROVIDER_DATA,
                    "name": "Renamed SSO",
                    "client_secret": "",
                }
            ]
        },
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    updated = OpenIdConnectAppAuthProvider.objects.get()
    assert updated.name == "Renamed SSO"
    assert updated.client_secret == "client-secret"


@pytest.mark.django_db
def test_oidc_app_auth_login_redirects_to_provider(api_client, data_fixture):
    _, _, user_source, provider = _create_provider(data_fixture)
    url = reverse(
        "api:user_sources:sso_oidc_openid_connect:login",
        kwargs={"user_source_uid": user_source.uid, "provider_id": provider.id},
    )

    response = api_client.get(url)
    assert response.status_code == 302
    location = response["Location"]
    assert location.startswith(PROVIDER_DATA["authorization_endpoint"] + "?")
    query = parse_qs(urlsplit(location).query)
    assert query["client_id"] == ["client-id"]
    assert query["response_type"] == ["code"]
    assert query["redirect_uri"][0].endswith(
        f"/api/user-source/{user_source.uid}/sso/oidc/callback/"
    )
    assert "state" in query


@pytest.mark.django_db
def test_oidc_app_auth_callback_provisions_user_and_returns_token(
    api_client, data_fixture
):
    _, _, user_source, provider = _create_provider(data_fixture)
    login_url = reverse(
        "api:user_sources:sso_oidc_openid_connect:login",
        kwargs={"user_source_uid": user_source.uid, "provider_id": provider.id},
    )
    login_response = api_client.get(login_url)
    state = parse_qs(urlsplit(login_response["Location"]).query)["state"][0]

    callback_url = reverse(
        "api:user_sources:sso_oidc_openid_connect:callback",
        kwargs={"user_source_uid": user_source.uid},
    )
    with patch.object(
        OIDCService, "exchange_code", return_value={"access_token": "access"}
    ) as exchange_code, patch.object(
        OIDCService,
        "get_user_info",
        return_value={"email": "oidc-user@example.com", "name": "OIDC User"},
    ):
        response = api_client.get(
            callback_url, {"code": "auth-code", "state": state}
        )

    assert response.status_code == 302, response.content
    assert exchange_code.call_args[0][0] == "auth-code"

    location = response["Location"]
    query = parse_qs(urlsplit(location).query)
    assert f"user_source_oidc_token__{user_source.id}" in query, location
    token = query[f"user_source_oidc_token__{user_source.id}"][0]
    decoded = UserSourceToken(token)
    assert decoded[USER_SOURCE_CLAIM] == user_source.uid
    assert decoded[EMAIL_CLAIM] == "oidc-user@example.com"

    # The user has been provisioned in the user source table.
    type_ = user_source.get_type()
    created_user = type_.get_user(user_source, email="oidc-user@example.com")
    assert created_user.username == "OIDC User"


@pytest.mark.django_db
def test_oidc_app_auth_callback_rejects_invalid_state(api_client, data_fixture):
    _, _, user_source, provider = _create_provider(data_fixture)
    callback_url = reverse(
        "api:user_sources:sso_oidc_openid_connect:callback",
        kwargs={"user_source_uid": user_source.uid},
    )
    response = api_client.get(
        callback_url, {"code": "auth-code", "state": "not-a-valid-state"}
    )
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_state"


@pytest.mark.django_db
def test_oidc_app_auth_callback_redirects_with_error(api_client, data_fixture):
    _, _, user_source, provider = _create_provider(data_fixture)
    login_url = reverse(
        "api:user_sources:sso_oidc_openid_connect:login",
        kwargs={"user_source_uid": user_source.uid, "provider_id": provider.id},
    )
    login_response = api_client.get(login_url)
    state = parse_qs(urlsplit(login_response["Location"]).query)["state"][0]

    callback_url = reverse(
        "api:user_sources:sso_oidc_openid_connect:callback",
        kwargs={"user_source_uid": user_source.uid},
    )
    with patch(
        "baserow.core.sso.oidc.advocate.post", side_effect=ConnectionError()
    ):
        response = api_client.get(
            callback_url, {"code": "auth-code", "state": state}
        )

    assert response.status_code == 302
    query = parse_qs(urlsplit(response["Location"]).query)
    assert query[f"oidc_error__{user_source.id}"] == ["provider_error"]


@pytest.mark.django_db
def test_oidc_user_creation(data_fixture):
    _, _, user_source, _ = _create_provider(data_fixture)
    created, was_created = user_source.get_type().get_or_create_user(
        user_source, email="oidc-create@example.com", name="OIDC Created"
    )
    assert was_created
    assert created.email == "oidc-create@example.com"

