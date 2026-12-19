import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0217_rename_rowcomment_index"),
    ]

    operations = [
        migrations.CreateModel(
            name="GitlabDataSync",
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
                ("gitlab_token", models.CharField(max_length=255)),
                (
                    "gitlab_project_id",
                    models.CharField(
                        help_text="The id of the GitLab project to sync the issues from.",
                        max_length=255,
                    ),
                ),
            ],
            options={
                "abstract": False,
            },
            bases=("database.datasync",),
        ),
    ]
