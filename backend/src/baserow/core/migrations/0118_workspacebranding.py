import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0117_workspacessoconfiguration"),
    ]

    operations = [
        migrations.CreateModel(
            name="WorkspaceBranding",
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
                    "logo",
                    models.ForeignKey(
                        blank=True,
                        help_text="The custom logo of the workspace.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="core.userfile",
                    ),
                ),
                (
                    "workspace",
                    models.OneToOneField(
                        help_text="The workspace this branding belongs to.",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="branding",
                        to="core.workspace",
                    ),
                ),
            ],
        ),
    ]
