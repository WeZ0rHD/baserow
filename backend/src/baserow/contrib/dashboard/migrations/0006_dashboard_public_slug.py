import secrets

from django.db import migrations, models


def populate_unique_slugs(apps, schema_editor):
    Dashboard = apps.get_model("dashboard", "Dashboard")
    for dashboard in Dashboard.objects.all():
        dashboard.slug = secrets.token_urlsafe()
        dashboard.save(update_fields=["slug"])


class Migration(migrations.Migration):
    dependencies = [
        ("dashboard", "0005_chartwidget_chart_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="dashboard",
            name="public",
            field=models.BooleanField(
                default=False,
                help_text="Indicates whether the dashboard is publicly accessible "
                "to visitors.",
                db_index=True,
            ),
        ),
        # Add the slug as a nullable plain column first, so existing rows can be
        # filled with distinct values before adding the unique constraint.
        migrations.AddField(
            model_name="dashboard",
            name="slug",
            field=models.CharField(max_length=255, null=True),
        ),
        migrations.RunPython(populate_unique_slugs, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="dashboard",
            name="slug",
            field=models.SlugField(
                default=secrets.token_urlsafe,
                help_text="The unique slug where the dashboard can be accessed "
                "publicly on.",
                unique=True,
                db_index=True,
            ),
        ),
    ]
