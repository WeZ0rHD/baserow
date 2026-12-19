import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0219_hubspotdatasync"),
    ]

    operations = [
        migrations.CreateModel(
            name="JiraDataSync",
            fields=[
                (
                    "datasync_ptr",
                    models.OneToOneField(
                        auto_created=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        parent_link=True,
                        primary_key=True,
                        serialize=False,
                        to="database.datasync",
                    ),
                ),
                ("jira_url", models.URLField(max_length=2000)),
                ("jira_email", models.CharField(max_length=255)),
                ("jira_token", models.CharField(max_length=255)),
                (
                    "jira_project_key",
                    models.CharField(blank=True, default="", max_length=255),
                ),
            ],
            options={
                "abstract": False,
            },
            bases=("database.datasync",),
        ),
    ]
