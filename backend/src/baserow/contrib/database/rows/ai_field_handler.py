from typing import List, Optional

from django.contrib.auth.models import AbstractUser

from baserow.contrib.database.fields.models import AiField
from baserow.contrib.database.rows.operations import UpdateDatabaseRowOperationType
from baserow.contrib.database.rows.runtime_formula_contexts import (
    HumanReadableRowContext,
)
from baserow.core.generative_ai.registries import generative_ai_model_type_registry
from baserow.core.handler import CoreHandler


class AiFieldImproperlyConfigured(Exception):
    """Raised when the AI field cannot be generated because of its configuration."""


class AiFieldHandler:
    def get_ai_field_settings(self, ai_field: AiField):
        """
        Returns the generative AI type instance and the model to use for the field.
        Falls back to the first enabled provider and model when they are not
        explicitly configured.

        :param ai_field: The AI field to get the settings for.
        :raises AiFieldImproperlyConfigured: If no provider or model is available.
        :return: A tuple with the AI type instance and the model name.
        """

        workspace = ai_field.table.database.workspace

        if ai_field.ai_generative_ai_type:
            ai_type = generative_ai_model_type_registry.get(
                ai_field.ai_generative_ai_type
            )
        else:
            enabled_types = [
                ai_model_type
                for ai_model_type in generative_ai_model_type_registry.get_all()
                if ai_model_type.is_enabled(workspace)
            ]
            if not enabled_types:
                raise AiFieldImproperlyConfigured(
                    "No generative AI provider is configured."
                )
            ai_type = enabled_types[0]

        available_models = ai_type.get_enabled_models(workspace)
        model = ai_field.ai_generative_ai_model or (
            available_models[0] if available_models else None
        )
        if not model:
            raise AiFieldImproperlyConfigured("No generative AI model is available.")

        return ai_type, model

    def render_prompt(self, ai_field: AiField, row) -> str:
        """
        Renders the prompt of the AI field for the provided row by replacing the
        `field_{id}` placeholders with the human readable values of the row.

        :param ai_field: The AI field to render the prompt for.
        :param row: The row to render the prompt with.
        :return: The rendered prompt.
        """

        prompt = ai_field.ai_prompt or ""
        row_values = HumanReadableRowContext(
            row, exclude_field_ids=[ai_field.id]
        ).human_readable_row_values

        for placeholder, value in row_values.items():
            prompt = prompt.replace(placeholder, "" if value is None else str(value))

        return prompt.strip()

    def generate_values(
        self,
        user: AbstractUser,
        ai_field: AiField,
        row_ids: Optional[List[int]] = None,
        limit: Optional[int] = None,
    ) -> int:
        """
        Generates the values of the provided AI field for the targeted rows by
        prompting the configured generative AI model.

        :param user: The user on whose behalf the values are generated.
        :param ai_field: The AI field to generate the values for.
        :param row_ids: The ids of the rows to generate values for. All rows if None.
        :param limit: The maximum number of rows to generate values for.
        :return: A tuple with the number of rows that have been updated and a
            mapping of row ids to their generated values.
        """

        table = ai_field.table
        CoreHandler().check_permissions(
            user,
            UpdateDatabaseRowOperationType.type,
            workspace=table.database.workspace,
            context=table,
        )

        ai_type, model = self.get_ai_field_settings(ai_field)
        workspace = table.database.workspace
        table_model = table.get_model()

        output_type = None
        if ai_field.ai_output_type == 'choice':
            choices = [option.value for option in ai_field.select_options.all()]
            if choices:
                output_type = choices

        queryset = table_model.objects.all()
        if row_ids:
            queryset = queryset.filter(id__in=row_ids)
        if limit:
            queryset = queryset[:limit]

        updated = 0
        generated_values = {}
        for row in queryset:
            prompt = self.render_prompt(ai_field, row)
            if not prompt:
                continue
            value = ai_type.prompt(model=model, prompt=prompt, workspace=workspace, output_type=output_type)
            if value is None:
                continue
            table_model.objects.filter(id=row.id).update(
                **{ai_field.db_column: value}
            )
            generated_values[row.id] = value
            updated += 1

        return updated, generated_values
