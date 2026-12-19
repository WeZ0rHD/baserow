from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0216_githubdatasync"),
    ]

    operations = [
        migrations.RenameIndex(
            model_name="rowcomment",
            new_name="database_ro_table_i_266bb4_idx",
            old_name="database_ro_table_i_8f2b0e_idx",
        ),
    ]
