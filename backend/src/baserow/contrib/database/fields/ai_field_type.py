from django.db import models

from rest_framework import serializers
from baserow.contrib.database.api.fields.serializers import SelectOptionSerializer

from .field_types import SelectOptionBaseFieldType, TextFieldType
from .models import AiField


class AiFieldType(TextFieldType, SelectOptionBaseFieldType):
    type = "ai"
    model_class = AiField
    allowed_fields = [
        "ai_generative_ai_type",
        "ai_generative_ai_model",
        "ai_output_type",
        "ai_prompt", "select_options",
    ]
    serializer_field_names = allowed_fields
    serializer_field_overrides = {
        "select_options": SelectOptionSerializer(many=True, required=False),
        "ai_generative_ai_type": serializers.CharField(
            required=False,
            allow_null=True,
            allow_blank=True,
            help_text="The generative AI provider type (e.g., 'openai').",
        ),
        "ai_generative_ai_model": serializers.CharField(
            required=False,
            allow_null=True,
            allow_blank=True,
            help_text="The specific AI model to use (e.g., 'gpt-4').",
        ),
        "ai_output_type": serializers.ChoiceField(
            required=False,
            choices=[("text", "text")],
            default="text",
            help_text="The type of the generated output.",
        ),
        "ai_prompt": serializers.CharField(
            required=False,
            allow_blank=True,
            default="",
            help_text="The prompt sent to the AI model. Can reference other fields "
            "with field_{id}.",
        ),
    }
    _can_group_by = True

    def get_model_field(self, instance, **kwargs):
        return models.TextField(blank=True, null=True, **kwargs)

    def get_serializer_field(self, instance, **kwargs):
        required = kwargs.get("required", False)
        return serializers.CharField(
            required=required,
            allow_null=not required,
            allow_blank=True,
            **kwargs,
        )

    def can_be_primary_field(self, field_or_values) -> bool:
        return False
