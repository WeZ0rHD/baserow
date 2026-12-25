from typing import Any, Dict, Optional
from urllib.parse import urljoin

from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import AbstractUser
from django.urls import include, path, reverse

from rest_framework import exceptions, serializers

from baserow.api.exceptions import RequestBodyValidationException
from baserow.contrib.database.fields.exceptions import FieldDoesNotExist
from baserow.contrib.database.fields.field_types import PasswordFieldType
from baserow.contrib.database.fields.handler import FieldHandler
from baserow.contrib.integrations.local_baserow.models import (
    LocalBaserowPasswordAppAuthProvider,
    OpenIdConnectAppAuthProvider,
)
from baserow.core.app_auth_providers.auth_provider_types import AppAuthProviderType
from baserow.core.app_auth_providers.types import AppAuthProviderTypeDict
from baserow.core.auth_provider.types import AuthProviderModelSubClass
from baserow.core.user_sources.types import UserSourceSubClass
from baserow.core.user_sources.user_source_user import UserSourceUser


class LocalBaserowPasswordAppAuthProviderType(AppAuthProviderType):
    """
    Password authentication provider for a local Baserow user source. The password
    is stored in a password field of the table that holds the application users.
    """

    type = "local_baserow_password"
    model_class = LocalBaserowPasswordAppAuthProvider
    compatible_user_source_types = ["local_baserow"]
    field_types_allowed_as_password = [PasswordFieldType.type]

    serializer_field_names = ["password_field_id"]
    public_serializer_field_names = []
    allowed_fields = ["password_field"]
    serializer_field_overrides = {
        "password_field_id": serializers.IntegerField(
            required=False,
            allow_null=True,
            help_text="The id of the field containing the password of the user.",
        ),
    }
    public_serializer_field_overrides = {}

    class SerializedDict(AppAuthProviderTypeDict):
        password_field_id: int

    def can_create_new_providers(
        self,
        user_source: Optional[UserSourceSubClass] = None,
        **kwargs,
    ) -> bool:
        return user_source is None or not self.model_class.objects.filter(
            user_source=user_source
        ).exists()

    def prepare_values(
        self,
        values: Dict[str, Any],
        user: AbstractUser,
        instance: Optional[LocalBaserowPasswordAppAuthProvider] = None,
    ) -> Dict[str, Any]:
        values = super().prepare_values(values, user, instance)

        if "password_field_id" not in values:
            return values

        password_field_id = values.pop("password_field_id")
        if password_field_id is None:
            values["password_field"] = None
            return values

        user_source = values.get("user_source")
        if user_source is None and instance is not None:
            user_source = instance.user_source
        table = getattr(user_source, "table", None) if user_source is not None else None

        if table is None:
            raise RequestBodyValidationException(
                {
                    "password_field_id": [
                        {
                            "detail": (
                                "Please select a table before selecting this field."
                            ),
                            "code": "missing_table",
                        }
                    ]
                }
            )

        try:
            field = FieldHandler().get_field(password_field_id)
        except FieldDoesNotExist as exc:
            raise RequestBodyValidationException(
                {
                    "password_field_id": [
                        {
                            "detail": "The provided Id doesn't exist.",
                            "code": "invalid_field",
                        }
                    ]
                }
            ) from exc

        if field.table_id != table.id:
            raise RequestBodyValidationException(
                {
                    "password_field_id": [
                        {
                            "detail": (
                                f"The field with ID {password_field_id} is not "
                                "related to the given table."
                            ),
                            "code": "invalid_field",
                        }
                    ]
                }
            )

        if field.get_type().type not in self.field_types_allowed_as_password:
            raise RequestBodyValidationException(
                {
                    "password_field_id": [
                        {
                            "detail": (
                                "This field type can't be used as password."
                            ),
                            "code": "invalid_field",
                        }
                    ]
                }
            )

        values["password_field"] = field
        return values

    def after_user_source_update(
        self,
        user: AbstractUser,
        instance: AuthProviderModelSubClass,
        user_source: UserSourceSubClass,
    ):
        if (
            instance.password_field_id
            and instance.password_field.table_id != user_source.table_id
        ):
            instance.password_field = None
            instance.save()

    def is_configured(self, auth_provider: AuthProviderModelSubClass) -> bool:
        return bool(auth_provider.password_field_id)

    def deserialize_property(
        self,
        prop_name: str,
        value: Any,
        id_mapping: Dict[str, Dict[int, int]],
        files_zip=None,
        storage=None,
        cache=None,
        **kwargs,
    ) -> Any:
        if (
            prop_name == "password_field_id"
            and value
            and "database_fields" in id_mapping
        ):
            return id_mapping["database_fields"].get(value)

        return super().deserialize_property(
            prop_name,
            value,
            id_mapping,
            files_zip=files_zip,
            storage=storage,
            cache=cache,
            **kwargs,
        )

    def get_user_model_field_ids(
        self, auth_provider: AuthProviderModelSubClass
    ) -> list[int]:
        return [auth_provider.password_field_id] if auth_provider.password_field_id else []

    def authenticate(
        self,
        auth_provider: AuthProviderModelSubClass,
        email: str,
        password: str,
    ) -> UserSourceUser:
        user_source = auth_provider.user_source.specific
        user = user_source.get_type().get_user(user_source, email=email)

        encoded_password = getattr(
            user.original_user, f"field_{auth_provider.password_field_id}", None
        )
        if encoded_password and check_password(password, encoded_password):
            return user

        raise exceptions.AuthenticationFailed(
            "Your credentials are invalid.", "invalid_credentials"
        )


class OpenIdConnectAppAuthProviderType(AppAuthProviderType):
    """
    OpenID Connect authentication provider for application users. The users
    authenticate on an external identity provider and are provisioned in the
    user source of the application.
    """

    type = "openid_connect"
    model_class = OpenIdConnectAppAuthProvider
    compatible_user_source_types = ["local_baserow"]

    allowed_fields = [
        "name",
        "authorization_endpoint",
        "token_endpoint",
        "userinfo_endpoint",
        "client_id",
        "client_secret",
        "scopes",
    ]
    serializer_field_names = [
        "name",
        "authorization_endpoint",
        "token_endpoint",
        "userinfo_endpoint",
        "client_id",
        "client_secret",
        "scopes",
    ]
    serializer_field_overrides = {
        "name": serializers.CharField(
            required=False,
            allow_blank=True,
            help_text="The name displayed for this authentication provider.",
        ),
        "authorization_endpoint": serializers.URLField(
            required=True,
            help_text="The URL to redirect the user to in order to start the login.",
        ),
        "token_endpoint": serializers.URLField(
            required=True,
            help_text="The URL used to exchange the authorization code for tokens.",
        ),
        "userinfo_endpoint": serializers.URLField(
            required=True,
            help_text="The URL used to fetch the user information.",
        ),
        "client_id": serializers.CharField(
            required=True,
            max_length=191,
            help_text="The client id of the identity provider.",
        ),
        "client_secret": serializers.CharField(
            required=False,
            allow_blank=True,
            max_length=191,
            write_only=True,
            help_text=(
                "The client secret of the identity provider. Leave empty to keep "
                "the existing secret when updating."
            ),
        ),
        "scopes": serializers.CharField(
            required=False,
            allow_blank=True,
            max_length=255,
            help_text="The scopes requested to the identity provider.",
        ),
    }
    public_serializer_field_names = ["name"]
    public_serializer_field_overrides = {}

    class SerializedDict(AppAuthProviderTypeDict):
        id: int
        type: str
        domain: str
        enabled: bool
        name: str
        authorization_endpoint: str
        token_endpoint: str
        userinfo_endpoint: str
        client_id: str
        client_secret: str
        scopes: str

    def is_configured(self, auth_provider: AuthProviderModelSubClass) -> bool:
        return bool(
            auth_provider.authorization_endpoint
            and auth_provider.token_endpoint
            and auth_provider.userinfo_endpoint
            and auth_provider.client_id
            and auth_provider.client_secret
        )

    def prepare_values(
        self,
        values: Dict[str, Any],
        user: AbstractUser,
        instance: Optional[OpenIdConnectAppAuthProvider] = None,
    ) -> Dict[str, Any]:
        if instance is None:
            if not values.get("client_secret"):
                raise RequestBodyValidationException(
                    {
                        "client_secret": [
                            {
                                "detail": "This field is required.",
                                "code": "required",
                            }
                        ]
                    }
                )
        elif not values.get("client_secret"):
            # The secret is never returned by the API. When the field is left empty
            # during an update the existing secret is kept.
            values.pop("client_secret", None)

        return super().prepare_values(values, user, instance)

    def get_callback_url(self, instance: OpenIdConnectAppAuthProvider) -> str:
        return urljoin(
            settings.PUBLIC_BACKEND_URL,
            reverse(
                f"api:user_sources:sso_oidc_{self.type}:callback",
                args=(instance.user_source.uid,),
            ),
        )

    def get_api_urls(self):
        from baserow.contrib.integrations.local_baserow.oidc_views import (
            OpenIdConnectAppAuthCallbackView,
            OpenIdConnectAppAuthLoginView,
        )

        urls = [
            path(
                "user-source/<str:user_source_uid>/sso/oidc/"
                "<int:provider_id>/login/",
                OpenIdConnectAppAuthLoginView.as_view(),
                name="login",
            ),
            path(
                "user-source/<str:user_source_uid>/sso/oidc/callback/",
                OpenIdConnectAppAuthCallbackView.as_view(),
                name="callback",
            ),
        ]
        return [path("", include((urls, f"sso_oidc_{self.type}")))]

    def get_pytest_params(self, pytest_data_fixture) -> dict[str, Any]:
        return {
            "name": "OIDC provider",
            "authorization_endpoint": "https://idp.example.com/authorize",
            "token_endpoint": "https://idp.example.com/token",
            "userinfo_endpoint": "https://idp.example.com/userinfo",
            "client_id": "client-id",
            "client_secret": "client-secret",
            "scopes": "openid email profile",
        }
