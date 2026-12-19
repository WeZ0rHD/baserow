from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("dashboard", "0004_chartwidget"),
    ]

    operations = [
        migrations.AddField(
            model_name="chartwidget",
            name="chart_type",
            field=models.CharField(
                default="bar",
                help_text="The type of chart to display (bar, line or pie).",
                max_length=20,
            ),
        ),
    ]
