import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0115_workspacerole"),
    ]

    operations = [
        migrations.AddField(
            model_name="workspaceuser",
            name="role",
            field=models.ForeignKey(
                blank=True,
                help_text="The custom role assigned to the user in this workspace, "
                "if any.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                to="core.workspacerole",
            ),
        ),
    ]
