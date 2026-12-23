from baserow.core.app_auth_providers.auth_provider_types import (
    PasswordAppAuthProviderType,
)
from baserow.core.app_auth_providers.registries import (
    app_auth_provider_type_registry,
)


def test_password_app_auth_provider_is_registered():
    provider_type = app_auth_provider_type_registry.get("password")

    assert isinstance(provider_type, PasswordAppAuthProviderType)
    assert provider_type.get_login_options() == {"type": "password"}
