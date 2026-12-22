from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0118_workspacebranding"),
    ]

    operations = [
        migrations.AddField(
            model_name="mcpendpoint",
            name="enabled_tools",
            field=models.JSONField(
                blank=True,
                default=list,
                help_text="The names of the tools enabled for this endpoint. If "
                "empty, the default availability of each tool is used.",
            ),
        ),
    ]
