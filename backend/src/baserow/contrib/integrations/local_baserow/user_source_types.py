from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.cache import cache
from django.db.models import QuerySet

from loguru import logger
from rest_framework import serializers

from baserow.api.exceptions import RequestBodyValidationException
from baserow.contrib.database.fields.exceptions import FieldDoesNotExist
from baserow.contrib.database.fields.field_types import (
    EmailFieldType,
    FormulaFieldType,
    LongTextFieldType,
    NumberFieldType,
    SingleSelectFieldType,
    TextFieldType,
    UUIDFieldType,
)
from baserow.contrib.database.fields.handler import FieldHandler
from baserow.contrib.database.fields.registries import FieldType
from baserow.contrib.database.rows.actions import CreateRowsActionType
from baserow.contrib.database.rows.operations import ReadDatabaseRowOperationType
from baserow.contrib.database.search.handler import SearchHandler
from baserow.contrib.database.table.exceptions import TableDoesNotExist
from baserow.contrib.database.table.handler import TableHandler
from baserow.contrib.integrations.local_baserow.models import (
    LocalBaserowPasswordAppAuthProvider,
    LocalBaserowUserSource,
)
from baserow.core.app_auth_providers.handler import AppAuthProviderHandler
from baserow.core.formula.validator import ensure_string
from baserow.core.handler import CoreHandler
from baserow.core.trash.handler import TrashHandler
from baserow.core.user.exceptions import UserNotFound
from baserow.core.user_sources.exceptions import UserSourceImproperlyConfigured
from baserow.core.user_sources.registries import UserSourceCount, UserSourceType
from baserow.core.user_sources.types import UserSourceDict
from baserow.core.user_sources.user_source_user import UserSourceUser


class LocalBaserowUserSourceType(UserSourceType):
    """
    User source that reads application user accounts from a table of the local
    Baserow instance.
    """

    type = "local_baserow"
    model_class = LocalBaserowUserSource

    field_types_allowed_as_name = [
        EmailFieldType.type,
        TextFieldType.type,
        LongTextFieldType.type,
        NumberFieldType.type,
        UUIDFieldType.type,
    ]
    field_types_allowed_as_email = [
        EmailFieldType.type,
        TextFieldType.type,
        LongTextFieldType.type,
    ]
    field_types_allowed_as_role = [
        TextFieldType.type,
        SingleSelectFieldType.type,
        FormulaFieldType.type,
    ]

    class SerializedDict(UserSourceDict):
        table_id: int
        email_field_id: int
        name_field_id: int
        role_field_id: int

    serializer_field_names = [
        "table_id",
        "email_field_id",
        "name_field_id",
        "role_field_id",
    ]
    allowed_fields = ["table", "email_field", "name_field", "role_field"]
    fields_to_configure = ["integration", "table", "email_field", "name_field"]

    serializer_field_overrides = {
        "table_id": serializers.IntegerField(
            required=False,
            allow_null=True,
            help_text="The id of the table that stores the application users.",
        ),
        "email_field_id": serializers.IntegerField(
            required=False,
            allow_null=True,
            help_text="The id of the field containing the email of the user.",
        ),
        "name_field_id": serializers.IntegerField(
            required=False,
            allow_null=True,
            help_text="The id of the field containing the name of the user.",
        ),
        "role_field_id": serializers.IntegerField(
            required=False,
            allow_null=True,
            help_text="The id of the field containing the role of the user.",
        ),
    }

    def enhance_queryset(self, queryset):
        return queryset.select_related(
            "table__database__workspace",
            "email_field",
            "name_field",
            "role_field",
        )

    def _find_table(self, table_id: int):
        try:
            return TableHandler().get_table(table_id)
        except TableDoesNotExist as exc:
            raise RequestBodyValidationException(
                {
                    "table_id": [
                        {
                            "detail": f"The table with ID {table_id} doesn't exist.",
                            "code": "invalid_table",
                        }
                    ]
                }
            ) from exc

    def _resolve_table(
        self,
        values: Dict[str, Any],
        instance: Optional[LocalBaserowUserSource],
    ) -> Optional[Dict[str, Any]]:
        if "table_id" not in values:
            return None

        table_id = values.pop("table_id")
        if table_id is None:
            values["table"] = None
            return None

        table = self._find_table(table_id)

        integration = values.get("integration")
        if integration is None and instance is not None:
            integration = instance.integration

        if (
            integration is None
            or table.database.workspace_id != integration.application.workspace_id
        ):
            raise RequestBodyValidationException(
                {
                    "table_id": [
                        {
                            "detail": (
                                f"The table with ID {table.id} is not related to "
                                "the given workspace."
                            ),
                            "code": "invalid_table",
                        }
                    ]
                }
            )

        values["table"] = table

        # The fields depend on the selected table. When the table changes we must
        # forget the fields that were selected for the previous table.
        if instance is not None:
            for attr in ("email_field", "name_field", "role_field"):
                field = getattr(instance, attr)
                if field is not None and field.table_id != table.id:
                    values[f"{attr}_id"] = None

        return table

    def _resolve_field(
        self,
        values: Dict[str, Any],
        field_id_key: str,
        model_attr: str,
        allowed_types: List[str],
        table,
        error_code: str,
    ):
        if field_id_key not in values:
            return

        field_id = values.pop(field_id_key)
        if field_id is None:
            values[model_attr] = None
            return

        if table is None:
            raise RequestBodyValidationException(
                {
                    field_id_key: [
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
            field = FieldHandler().get_field(field_id)
        except FieldDoesNotExist as exc:
            raise RequestBodyValidationException(
                {
                    field_id_key: [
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
                    field_id_key: [
                        {
                            "detail": (
                                f"The field with ID {field_id} is not related to "
                                "the given table."
                            ),
                            "code": "invalid_field",
                        }
                    ]
                }
            )

        if field.get_type().type not in allowed_types:
            raise RequestBodyValidationException(
                {
                    field_id_key: [
                        {
                            "detail": "This field type can't be used here.",
                            "code": "invalid_field",
                        }
                    ]
                }
            )

        values[model_attr] = field

    def prepare_values(
        self,
        values: Dict[str, Any],
        user: AbstractUser,
        instance: Optional[LocalBaserowUserSource] = None,
    ) -> Dict[str, Any]:
        values = super().prepare_values(values, user, instance)

        table = self._resolve_table(values, instance)
        table_to_check = table
        if table_to_check is None and instance is not None:
            table_to_check = instance.table

        self._resolve_field(
            values,
            "email_field_id",
            "email_field",
            self.field_types_allowed_as_email,
            table_to_check,
            "email_field",
        )
        self._resolve_field(
            values,
            "name_field_id",
            "name_field",
            self.field_types_allowed_as_name,
            table_to_check,
            "name_field",
        )
        self._resolve_field(
            values,
            "role_field_id",
            "role_field",
            self.field_types_allowed_as_role,
            table_to_check,
            "role_field",
        )

        return values

    def after_update(
        self,
        user: AbstractUser,
        user_source: LocalBaserowUserSource,
        values: Dict[str, Any],
        trigger_user_count_update: bool = False,
    ):
        if "auth_provider" not in values and "table" in values:
            for auth_provider in list(
                AppAuthProviderHandler.list_app_auth_providers_for_user_source(
                    user_source
                )
            ):
                auth_provider.get_type().after_user_source_update(
                    user, auth_provider, user_source
                )

        if "auth_providers" in values:
            # Auth providers are recreated when the user source is updated. The
            # client secret is write-only, so keep the existing one when the client
            # didn't send a new secret.
            existing_secrets = {}
            for auth_provider in user_source.auth_providers.all():
                specific = auth_provider.specific
                if hasattr(specific, "client_secret"):
                    existing_secrets[specific.id] = specific.client_secret
            fallback_secret = next(iter(existing_secrets.values()), None)

            preserved = []
            for provider_values in values["auth_providers"]:
                provider_values = dict(provider_values)
                if (
                    provider_values.get("type") == "openid_connect"
                    and not provider_values.get("client_secret")
                ):
                    secret = existing_secrets.get(
                        provider_values.get("id"), fallback_secret
                    )
                    if secret:
                        provider_values["client_secret"] = secret
                preserved.append(provider_values)
            values["auth_providers"] = preserved

        return super().after_update(
            user, user_source, values, trigger_user_count_update
        )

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
        if value and prop_name == "table_id" and "database_tables" in id_mapping:
            return id_mapping["database_tables"].get(value)

        if (
            value
            and prop_name in ("email_field_id", "name_field_id", "role_field_id")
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

    def get_user_model(self, user_source: LocalBaserowUserSource):
        table = user_source.table
        integration = user_source.integration
        if (
            table is None
            or integration is None
            or TrashHandler.item_has_a_trashed_parent(table, check_item_also=True)
        ):
            raise UserSourceImproperlyConfigured("The table doesn't exist.")

        integration = integration.specific

        auth_providers = list(
            AppAuthProviderHandler.list_app_auth_providers_for_user_source(user_source)
        )
        provider_field_ids = [
            field_id
            for auth_provider in auth_providers
            for field_id in getattr(
                auth_provider.get_type(), "get_user_model_field_ids", lambda _: []
            )(auth_provider)
        ]

        field_ids = [
            field_id
            for field_id in (
                user_source.email_field_id,
                user_source.name_field_id,
                user_source.role_field_id,
                *provider_field_ids,
            )
            if field_id
        ]
        model = table.get_model(add_dependencies=False, field_ids=field_ids)

        CoreHandler().check_permissions(
            integration.authorized_user,
            ReadDatabaseRowOperationType.type,
            workspace=table.database.workspace,
            context=table,
        )

        return model

    def is_configured(
        self, user_source: LocalBaserowUserSource, raise_exception: bool = False
    ) -> bool:
        for field_name in self.fields_to_configure:
            value = getattr(user_source, f"{field_name}_id")
            current = getattr(user_source, field_name)
            if value is None or (
                field_name == "table"
                and TrashHandler.item_has_a_trashed_parent(
                    current, check_item_also=True
                )
            ):
                if raise_exception:
                    raise UserSourceImproperlyConfigured(
                        f"The {field_name} field is not configured."
                    )
                return False
            if field_name != "table" and getattr(current, "trashed", False):
                if raise_exception:
                    raise UserSourceImproperlyConfigured(
                        f"The {field_name} field is not configured."
                    )
                return False
        return True

    def gen_uid(self, user_source: LocalBaserowUserSource):
        table_id = user_source.table_id or 0
        email_field_id = user_source.email_field_id or 0
        role_field_id = user_source.role_field_id or 0
        return f"{user_source.id}_{table_id}_{email_field_id}_{role_field_id}"

    def role_type_is_allowed(self, role_field: Optional[FieldType]) -> bool:
        if role_field is None:
            return False
        return role_field.get_type().type in self.field_types_allowed_as_role

    def get_user_role(self, user, user_source: LocalBaserowUserSource) -> str:
        if not self.role_type_is_allowed(user_source.role_field):
            return self.get_default_user_role(user_source)

        value = getattr(user, user_source.role_field.db_column, "")
        if user_source.role_field.get_type().can_have_select_options:
            return (value.value if value else "").strip()

        return ensure_string(value).strip() if value is not None else ""

    def list_users(
        self,
        user_source: LocalBaserowUserSource,
        count: int = 5,
        search: str = "",
    ) -> Iterable[UserSourceUser]:
        if not self.is_configured(user_source):
            return []

        try:
            model = self.get_user_model(user_source)
        except UserSourceImproperlyConfigured:
            return []

        queryset = model.objects.all()
        if search:
            search_mode = SearchHandler.get_default_search_mode_for_table(
                user_source.table
            )
            queryset = queryset.search_all_fields(search, search_mode=search_mode)

        return [
            UserSourceUser(
                user_source,
                user,
                user.id,
                getattr(user, user_source.name_field.db_column),
                getattr(user, user_source.email_field.db_column),
                self.get_user_role(user, user_source),
            )
            for user in queryset[:count]
        ]

    def get_roles(self, user_source: LocalBaserowUserSource) -> List[str]:
        if not user_source.role_field:
            return [self.get_default_user_role(user_source)]

        if user_source.role_field.get_type().can_have_select_options:
            return sorted(
                set(
                    user_source.role_field.select_options.values_list(
                        "value", flat=True
                    )
                )
            )

        if not self.role_type_is_allowed(user_source.role_field):
            return []

        try:
            table = TableHandler().get_table(user_source.role_field.table.id)
        except TableDoesNotExist:
            return []

        column = user_source.role_field.db_column
        return [
            ensure_string(role).strip()
            for role in table.get_model()
            .objects.filter(**{f"{column}__isnull": False})
            .distinct()
            .values_list(column, flat=True)
            .order_by(column)
        ]

    def get_user(self, user_source: LocalBaserowUserSource, **kwargs):
        if not self.is_configured(user_source):
            raise UserNotFound()

        try:
            model = self.get_user_model(user_source)
        except UserSourceImproperlyConfigured as exc:
            raise UserNotFound() from exc

        user = None
        if kwargs.get("email") is not None:
            user = model.objects.filter(
                **{f"{user_source.email_field.db_column}__iexact": kwargs["email"]}
            ).first()
        if kwargs.get("user_id") is not None:
            try:
                user = model.objects.get(id=kwargs["user_id"])
            except model.DoesNotExist as exc:
                raise UserNotFound() from exc

        if user is None:
            raise UserNotFound()

        return UserSourceUser(
            user_source,
            user,
            user.id,
            getattr(user, f"field_{user_source.name_field_id}"),
            getattr(user, f"field_{user_source.email_field_id}"),
            self.get_user_role(user, user_source),
        )

    def create_user(
        self,
        user_source: LocalBaserowUserSource,
        email: str,
        name: str,
        role: Optional[str] = None,
    ) -> UserSourceUser:
        self.is_configured(user_source, raise_exception=True)

        integration = user_source.integration.specific
        model = user_source.table.get_model()

        row_values = {
            user_source.name_field.db_column: name,
            user_source.email_field.db_column: email,
        }
        if role and user_source.role_field_id:
            row_values[user_source.role_field.db_column] = role

        try:
            (user,) = CreateRowsActionType.do(
                user=integration.authorized_user,
                table=user_source.table,
                rows_values=[row_values],
                model=model,
            )
        except Exception as exc:
            logger.exception(exc)
            raise UserSourceImproperlyConfigured(
                "Error while creating the user"
            ) from exc

        return UserSourceUser(
            user_source,
            user,
            user.id,
            getattr(user, user_source.name_field.db_column),
            getattr(user, user_source.email_field.db_column),
            self.get_user_role(user, user_source),
        )

    def authenticate(self, user_source: LocalBaserowUserSource, **kwargs):
        self.is_configured(user_source, raise_exception=True)

        try:
            auth_provider = LocalBaserowPasswordAppAuthProvider.objects.get(
                user_source=user_source
            )
        except LocalBaserowPasswordAppAuthProvider.DoesNotExist as exc:
            raise UserSourceImproperlyConfigured() from exc

        if not auth_provider.get_type().is_configured(auth_provider):
            raise UserSourceImproperlyConfigured()

        return auth_provider.get_type().authenticate(
            auth_provider,
            kwargs.get("email", ""),
            kwargs.get("password", ""),
        )

    def _user_count_cache_key(self, user_source: LocalBaserowUserSource) -> str:
        return f"local_baserow_user_source_{user_source.id}_user_count"

    def _read_cached_user_count(
        self, user_source: LocalBaserowUserSource
    ) -> Optional[UserSourceCount]:
        cached = cache.get(self._user_count_cache_key(user_source))
        if cached is None:
            return None
        count, timestamp = cached.split("|", 1)
        return UserSourceCount(
            count=int(count),
            last_updated=datetime.fromtimestamp(float(timestamp), tz=timezone.utc),
        )

    def after_user_source_update_requires_user_recount(
        self, user_source: LocalBaserowUserSource, prepared_values: dict[str, Any]
    ) -> bool:
        return True

    def update_user_count(
        self, user_sources: QuerySet[LocalBaserowUserSource] = None
    ) -> Optional[UserSourceCount]:
        if not user_sources:
            field_q = {
                f"{field_name}__isnull": False
                for field_name in self.fields_to_configure
            }
            user_sources = self.enhance_queryset(
                self.model_class.objects.select_related(
                    "integration__application__workspace"
                ).filter(**field_q)
            )

        single_result = None
        by_table = defaultdict(list)
        for user_source in user_sources:
            if not self.is_configured(user_source):
                continue
            by_table[user_source.table_id].append(user_source)

        if not by_table:
            return None

        tables = TableHandler.get_tables().filter(id__in=list(by_table.keys()))
        for table in tables:
            model = table.get_model(field_ids=[])
            count = model.objects.count()
            now = datetime.now(tz=timezone.utc)
            for user_source in by_table[table.id]:
                cache.set(
                    self._user_count_cache_key(user_source),
                    f"{count}|{now.timestamp()}",
                    timeout=settings.BASEROW_ENTERPRISE_USER_SOURCE_COUNTING_CACHE_TTL_SECONDS,
                )
                if single_result is None:
                    single_result = UserSourceCount(count=count, last_updated=now)

        return single_result

    def get_user_count(
        self,
        user_source: LocalBaserowUserSource,
        force_recount: bool = False,
        update_if_uncached: bool = True,
    ) -> Optional[UserSourceCount]:
        if not self.is_configured(user_source):
            return None

        cached = self._read_cached_user_count(user_source)
        if (cached is not None and not force_recount) or not update_if_uncached:
            return cached

        from baserow.core.user_sources.handler import UserSourceHandler

        queryset = UserSourceHandler().get_user_sources(
            user_source.application,
            self.model_class.objects.filter(pk=user_source.pk),
            specific=True,
        )
        return self.update_user_count(queryset)
