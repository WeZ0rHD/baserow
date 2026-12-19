import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0208_gridview_frozen_column_count"),
    ]

    operations = [
        migrations.CreateModel(
            name="KanbanView",
            fields=[
                (
                    "view_ptr",
                    models.OneToOneField(
                        auto_created=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        parent_link=True,
                        primary_key=True,
                        serialize=False,
                        to="database.view",
                    ),
                ),
                (
                    "single_select_field",
                    models.ForeignKey(
                        blank=True,
                        help_text="References the single select field used to group "
                        "the rows into columns.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="kanban_view_single_select_field",
                        to="database.field",
                    ),
                ),
            ],
            options={
                "abstract": False,
            },
            bases=("database.view",),
        ),
    ]
