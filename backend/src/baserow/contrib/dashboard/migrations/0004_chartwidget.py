import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("dashboard", "0003_widget_dashboarddatasource_summarywidget"),
    ]

    operations = [
        migrations.CreateModel(
            name="ChartWidget",
            fields=[
                (
                    "summarywidget_ptr",
                    models.OneToOneField(
                        auto_created=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        parent_link=True,
                        primary_key=True,
                        serialize=False,
                        to="dashboard.summarywidget",
                    ),
                ),
            ],
            options={
                "abstract": False,
            },
            bases=("dashboard.summarywidget",),
        ),
    ]
