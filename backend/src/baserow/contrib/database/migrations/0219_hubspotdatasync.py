import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0218_gitlabdatasync"),
    ]

    operations = [
        migrations.CreateModel(
            name="HubspotDataSync",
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
                ("hubspot_token", models.CharField(max_length=255)),
            ],
            options={
                "abstract": False,
            },
            bases=("database.datasync",),
        ),
    ]
