import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0209_kanbanview"),
    ]

    operations = [
        migrations.CreateModel(
            name="KanbanViewFieldOptions",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "hidden",
                    models.BooleanField(
                        default=True,
                        help_text="Whether or not the field should be hidden in the "
                        "card.",
                    ),
                ),
                (
                    "order",
                    models.SmallIntegerField(
                        default=32767,
                        help_text="The order that the field has in the card. Lower "
                        "value is first.",
                    ),
                ),
                (
                    "field",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="database.field"
                    ),
                ),
                (
                    "kanban_view",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="database.kanbanview",
                    ),
                ),
            ],
            options={
                "ordering": ("order", "field_id"),
                "unique_together": {("kanban_view", "field")},
            },
        ),
        migrations.AddField(
            model_name="kanbanview",
            name="field_options",
            field=models.ManyToManyField(
                through="database.KanbanViewFieldOptions", to="database.Field"
            ),
        ),
    ]
