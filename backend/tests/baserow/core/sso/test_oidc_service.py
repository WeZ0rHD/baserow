from unittest.mock import MagicMock, patch

import pytest

from baserow.core.models import WorkspaceSSOConfiguration
from baserow.core.sso.oidc import OIDCError, OIDCService


def _fake_response(json_data, status_code=200):
    response = MagicMock()
    response.ok = status_code < 400
    response.status_code = status_code
    response.json.return_value = json_data
    return response


def _create_configuration(data_fixture, **kwargs):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    defaults = {
        "client_id": "client",
        "client_secret": "secret",
        "authorization_endpoint": "https://idp.example.com/authorize",
        "token_endpoint": "https://idp.example.com/token",
        "userinfo_endpoint": "https://idp.example.com/userinfo",
    }
    defaults.update(kwargs)
    return WorkspaceSSOConfiguration.objects.create(workspace=workspace, **defaults)


@pytest.mark.django_db
def test_get_authorization_url(data_fixture):
    configuration = _create_configuration(data_fixture, scopes="openid email")

    url = OIDCService(configuration).get_authorization_url(
        "https://app.example.com/callback", "state123"
    )

    assert url.startswith("https://idp.example.com/authorize?")
    assert "client_id=client" in url
    assert "state=state123" in url
    assert "response_type=code" in url
    assert "redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback" in url
    assert "scope=openid+email" in url


@pytest.mark.django_db
def test_exchange_code_and_get_user_info(data_fixture):
    configuration = _create_configuration(data_fixture)

    def fake_post(url, data=None, timeout=None):
        assert url == configuration.token_endpoint
        assert data["code"] == "code123"
        assert data["client_secret"] == "secret"
        return _fake_response({"access_token": "access"})

    def fake_get(url, headers=None, timeout=None):
        assert url == configuration.userinfo_endpoint
        assert headers["Authorization"] == "Bearer access"
        return _fake_response({"email": "alice@example.com", "name": "Alice"})

    service = OIDCService(configuration)
    with patch("baserow.core.sso.oidc.advocate.post", side_effect=fake_post):
        tokens = service.exchange_code(
            "code123", "https://app.example.com/callback"
        )
    with patch("baserow.core.sso.oidc.advocate.get", side_effect=fake_get):
        info = service.get_user_info(tokens["access_token"])

    assert info == {"email": "alice@example.com", "name": "Alice"}


@pytest.mark.django_db
def test_get_user_info_without_email(data_fixture):
    configuration = _create_configuration(data_fixture)

    with patch(
        "baserow.core.sso.oidc.advocate.get",
        return_value=_fake_response({"sub": "123"}),
    ):
        with pytest.raises(OIDCError):
            OIDCService(configuration).get_user_info("access")


@pytest.mark.django_db
def test_exchange_code_error_response(data_fixture):
    configuration = _create_configuration(data_fixture)

    with patch(
        "baserow.core.sso.oidc.advocate.post",
        return_value=_fake_response({"error": "invalid_grant"}, status_code=400),
    ):
        with pytest.raises(OIDCError):
            OIDCService(configuration).exchange_code("bad", "https://app/cb")
