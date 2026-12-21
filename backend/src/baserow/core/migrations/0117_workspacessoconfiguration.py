import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0116_workspaceuser_role"),
    ]

    operations = [
        migrations.CreateModel(
            name="WorkspaceSSOConfiguration",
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
                    "enabled",
                    models.BooleanField(
                        default=False,
                        help_text="Whether the single sign-on is enabled for this "
                        "workspace.",
                    ),
                ),
                ("client_id", models.CharField(blank=True, default="", max_length=255)),
                (
                    "client_secret",
                    models.CharField(blank=True, default="", max_length=255),
                ),
                (
                    "authorization_endpoint",
                    models.URLField(blank=True, default="", max_length=2000),
                ),
                (
                    "token_endpoint",
                    models.URLField(blank=True, default="", max_length=2000),
                ),
                (
                    "userinfo_endpoint",
                    models.URLField(blank=True, default="", max_length=2000),
                ),
                (
                    "scopes",
                    models.CharField(default="openid email profile", max_length=255),
                ),
                (
                    "workspace",
                    models.OneToOneField(
                        help_text="The workspace this configuration belongs to.",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="sso_configuration",
                        to="core.workspace",
                    ),
                ),
            ],
        ),
    ]
