from unittest.mock import patch

import pytest

from django.contrib.auth import get_user_model

from baserow.core.models import WorkspaceSSOConfiguration, WorkspaceUser
from baserow.core.sso.handler import SSOError, SSOHandler
from baserow.core.sso.oidc import OIDCService


def _create_configuration(data_fixture, enabled=True):
    user = data_fixture.create_user(email="alice@example.com")
    workspace = data_fixture.create_workspace(user=user)
    configuration = WorkspaceSSOConfiguration.objects.create(
        workspace=workspace,
        enabled=enabled,
        client_id="client",
        client_secret="secret",
        authorization_endpoint="https://idp.example.com/authorize",
        token_endpoint="https://idp.example.com/token",
        userinfo_endpoint="https://idp.example.com/userinfo",
    )
    return user, workspace, configuration


@pytest.mark.django_db
def test_complete_login_returns_tokens(data_fixture):
    user, workspace, _ = _create_configuration(data_fixture)

    data = SSOHandler().get_authorization_url(workspace.id, "https://app/cb")
    assert data["authorization_url"].startswith("https://idp.example.com/authorize?")
    assert "state=" in data["authorization_url"]

    with patch.object(
        OIDCService, "exchange_code", return_value={"access_token": "access"}
    ), patch.object(
        OIDCService,
        "get_user_info",
        return_value={"email": user.email, "name": "Alice"},
    ):
        logged_user = SSOHandler().complete_login(
            "code", data["state"], "https://app/cb"
        )

    assert logged_user == user


@pytest.mark.django_db
def test_complete_login_invalid_state(data_fixture):
    _create_configuration(data_fixture)

    with pytest.raises(SSOError):
        SSOHandler().complete_login("code", "invalid-state", "https://app/cb")


@pytest.mark.django_db
def test_complete_login_provisions_user(data_fixture):
    _, workspace, _ = _create_configuration(data_fixture)
    data = SSOHandler().get_authorization_url(workspace.id, "https://app/cb")

    with patch.object(
        OIDCService, "exchange_code", return_value={"access_token": "access"}
    ), patch.object(
        OIDCService,
        "get_user_info",
        return_value={"email": "new-user@example.com", "name": "New User"},
    ):
        logged_user = SSOHandler().complete_login(
            "code", data["state"], "https://app/cb"
        )

    assert logged_user.email == "new-user@example.com"

    User = get_user_model()
    provisioned = User.objects.get(email="new-user@example.com")
    assert WorkspaceUser.objects.filter(
        workspace=workspace, user=provisioned, permissions="MEMBER"
    ).exists()


@pytest.mark.django_db
def test_authorize_disabled_configuration(data_fixture):
    _, workspace, _ = _create_configuration(data_fixture, enabled=False)

    with pytest.raises(SSOError):
        SSOHandler().get_authorization_url(workspace.id, "https://app/cb")


@pytest.mark.django_db
def test_authorize_api(api_client, data_fixture):
    _, workspace, _ = _create_configuration(data_fixture)

    response = api_client.get(
        f"/api/sso/{workspace.id}/authorize/?redirect_uri=https://app.example.com/cb"
    )

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["authorization_url"].startswith("https://idp.example.com/authorize?")
    assert "state" in data


@pytest.mark.django_db
def test_sso_callback_api_logs_in_user(api_client, data_fixture):
    user = data_fixture.create_user(email="alice@example.com")
    workspace = data_fixture.create_workspace(user=user)
    WorkspaceSSOConfiguration.objects.create(
        workspace=workspace,
        enabled=True,
        client_id="client",
        client_secret="secret",
        authorization_endpoint="https://idp.example.com/authorize",
        token_endpoint="https://idp.example.com/token",
        userinfo_endpoint="https://idp.example.com/userinfo",
    )

    response = api_client.get(
        f"/api/sso/{workspace.id}/authorize/?redirect_uri=https://app.example.com/cb"
    )
    assert response.status_code == 200, response.content
    state = response.json()["state"]

    # The OIDC network boundary is mocked: everything else (state validation,
    # user lookup, login response) is the real code path.
    with patch.object(
        OIDCService, "exchange_code", return_value={"access_token": "access"}
    ), patch.object(
        OIDCService,
        "get_user_info",
        return_value={"email": "alice@example.com", "name": "Alice"},
    ):
        response = api_client.post(
            "/api/sso/callback/",
            {
                "code": "code",
                "state": state,
                "redirect_uri": "https://app.example.com/cb",
            },
            format="json",
        )

    assert response.status_code == 200, response.content
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["id"] == user.id
