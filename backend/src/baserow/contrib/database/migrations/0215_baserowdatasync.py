import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0214_aifield"),
    ]

    operations = [
        migrations.CreateModel(
            name="BaserowDataSync",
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
                ("baserow_url", models.URLField(max_length=2000)),
                ("baserow_token", models.CharField(max_length=255)),
                ("baserow_table_id", models.PositiveIntegerField()),
            ],
            options={
                "abstract": False,
            },
            bases=("database.datasync",),
        ),
    ]
