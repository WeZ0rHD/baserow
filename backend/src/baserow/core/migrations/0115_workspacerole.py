import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0114_alter_workspaceinvitation_message"),
    ]

    operations = [
        migrations.CreateModel(
            name="WorkspaceRole",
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
                    "name",
                    models.CharField(
                        help_text="The name of the role.", max_length=255
                    ),
                ),
                (
                    "permissions",
                    models.JSONField(
                        default=list,
                        help_text="The list of operation types allowed by this role.",
                    ),
                ),
                (
                    "order",
                    models.SmallIntegerField(
                        default=32767,
                        help_text="The order of the role in the list. Lower value is "
                        "first.",
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        help_text="The user who created the role.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "workspace",
                    models.ForeignKey(
                        help_text="The workspace the role belongs to.",
                        on_delete=django.db.models.deletion.CASCADE,
                        to="core.workspace",
                    ),
                ),
            ],
            options={
                "ordering": ("order", "id"),
                "unique_together": {("workspace", "name")},
            },
        ),
    ]
