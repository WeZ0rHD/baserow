from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0212_timelineview"),
    ]

    operations = [
        migrations.CreateModel(
            name="RowComment",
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
                    "row_id",
                    models.PositiveIntegerField(
                        help_text="The id of the row this comment belongs to."
                    ),
                ),
                (
                    "message",
                    models.TextField(help_text="The content of the comment."),
                ),
                ("created_on", models.DateTimeField(auto_now_add=True)),
                ("updated_on", models.DateTimeField(auto_now=True)),
                (
                    "table",
                    models.ForeignKey(
                        help_text="The table the commented row belongs to.",
                        on_delete=django.db.models.deletion.CASCADE,
                        to="database.table",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        help_text="The user who wrote the comment.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ("id",),
                "indexes": [
                    models.Index(
                        fields=["table", "row_id"], name="database_ro_table_i_8f2b0e_idx"
                    )
                ],
            },
        ),
    ]
