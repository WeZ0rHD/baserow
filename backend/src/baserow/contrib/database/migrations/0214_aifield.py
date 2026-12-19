import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0213_rowcomment"),
    ]

    operations = [
        migrations.CreateModel(
            name="AiField",
            fields=[
                (
                    "field_ptr",
                    models.OneToOneField(
                        auto_created=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        parent_link=True,
                        primary_key=True,
                        serialize=False,
                        to="database.field",
                    ),
                ),
                (
                    "ai_generative_ai_type",
                    models.CharField(
                        blank=True,
                        help_text="The generative AI provider type used to "
                        "generate the values.",
                        max_length=32,
                        null=True,
                    ),
                ),
                (
                    "ai_generative_ai_model",
                    models.CharField(
                        blank=True,
                        help_text="The generative AI model used to generate the "
                        "values.",
                        max_length=64,
                        null=True,
                    ),
                ),
                (
                    "ai_output_type",
                    models.CharField(
                        default="text",
                        help_text="The type of the generated output.",
                        max_length=16,
                    ),
                ),
                (
                    "ai_prompt",
                    models.TextField(
                        blank=True,
                        default="",
                        help_text="The prompt sent to the AI model. Can reference "
                        "other fields with field_{id}.",
                    ),
                ),
            ],
            options={
                "abstract": False,
            },
            bases=("database.field",),
        ),
    ]
