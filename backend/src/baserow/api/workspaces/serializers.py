from rest_framework import serializers

from baserow.core.action.models import Action
from baserow.core.generative_ai.registries import generative_ai_model_type_registry
from baserow.core.models import Workspace, WorkspaceRole, WorkspaceSSOConfiguration

from .users.serializers import WorkspaceUserSerializer, WorkspaceUserWorkspaceSerializer

__all__ = [
    "WorkspaceUserWorkspaceSerializer",
    "WorkspaceSerializer",
    "OrderWorkspacesSerializer",
    "WorkspaceUserSerializer",
]


class WorkspaceSerializer(serializers.ModelSerializer):
    generative_ai_models_enabled = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = (
            "id",
            "name",
            "generative_ai_models_enabled",
        )
        extra_kwargs = {
            "id": {"read_only": True},
            "generative_ai_models_enabled": {"read_only": True},
        }

    def get_generative_ai_models_enabled(self, object):
        return generative_ai_model_type_registry.get_enabled_models_per_type(object)


def get_generative_ai_settings_serializer():
    ai_model_types = {}
    for ai_model_type in generative_ai_model_type_registry.get_all():
        settings_serializer = ai_model_type.get_settings_serializer()
        ai_model_types[ai_model_type.type] = settings_serializer(required=False)
    return type(
        "GenerativeAISettingsSerializer",
        (serializers.Serializer,),
        ai_model_types,
    )


class PermissionObjectSerializer(serializers.Serializer):
    name = serializers.CharField(help_text="The permission manager name.")
    permissions = serializers.JSONField(
        help_text="The content of the permission object for this permission manager."
    )


class OrderWorkspacesSerializer(serializers.Serializer):
    workspaces = serializers.ListField(
        child=serializers.IntegerField(),
        help_text="Workspace ids in the desired order.",
    )

class ActionSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField(
        help_text="The user who performed the action."
    )

    class Meta:
        model = Action
        fields = ("id", "type", "user", "created_on", "undone_at", "action_group")

    def get_user(self, instance):
        if instance.user is None:
            return None
        return {"id": instance.user.id, "name": instance.user.first_name}


class WorkspaceRoleSerializer(serializers.ModelSerializer):
    permissions = serializers.ListField(
        child=serializers.CharField(allow_blank=False, trim_whitespace=True),
        required=False,
        allow_null=True,
        help_text="The list of operation type permissions allowed by this role.",
    )

    class Meta:
        model = WorkspaceRole
        fields = ("id", "name", "permissions", "order")
        extra_kwargs = {
            "id": {"read_only": True},
            "order": {"read_only": True},
        }

    def validate_permissions(self, value):
        from baserow.core.exceptions import OperationTypeDoesNotExist
        from baserow.core.registries import operation_type_registry

        unknown = []
        for permission in value or []:
            try:
                operation_type_registry.get(permission)
            except OperationTypeDoesNotExist:
                unknown.append(permission)
        if unknown:
            raise serializers.ValidationError(
                f"Unknown permissions: {', '.join(sorted(unknown))}."
            )
        return value


class WorkspaceRoleAssignSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(
        help_text="The id of the workspace member to assign the role to."
    )


class WorkspaceSSOConfigurationSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkspaceSSOConfiguration
        fields = (
            "enabled",
            "client_id",
            "client_secret",
            "authorization_endpoint",
            "token_endpoint",
            "userinfo_endpoint",
            "scopes",
        )
        extra_kwargs = {
            "client_secret": {"write_only": True, "required": False},
        }


class WorkspaceBrandingSerializer(serializers.Serializer):
    logo_file_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        help_text="The id of the uploaded user file to use as the workspace logo, "
        "or null to remove it.",
    )
    logo_file_name = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True,
        help_text="The name of the uploaded user file to use as the workspace "
        "logo. Alternative to logo_file_id.",
    )
