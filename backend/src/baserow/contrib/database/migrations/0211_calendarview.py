import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0210_kanbanviewfieldoptions"),
    ]

    operations = [
        migrations.CreateModel(
            name="CalendarView",
            fields=[
                (
                    "view_ptr",
                    models.OneToOneField(
                        auto_created=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        parent_link=True,
                        primary_key=True,
                        serialize=False,
                        to="database.view",
                    ),
                ),
                (
                    "date_field",
                    models.ForeignKey(
                        blank=True,
                        help_text="References the date field used to place the rows "
                        "on the calendar.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="calendar_view_date_field",
                        to="database.field",
                    ),
                ),
            ],
            options={
                "abstract": False,
            },
            bases=("database.view",),
        ),
        migrations.CreateModel(
            name="CalendarViewFieldOptions",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "hidden",
                    models.BooleanField(
                        default=True,
                        help_text="Whether or not the field should be hidden in the "
                        "card.",
                    ),
                ),
                (
                    "order",
                    models.SmallIntegerField(
                        default=32767,
                        help_text="The order that the field has in the card. Lower "
                        "value is first.",
                    ),
                ),
                (
                    "calendar_view",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="database.calendarview",
                    ),
                ),
                (
                    "field",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="database.field"
                    ),
                ),
            ],
            options={
                "ordering": ("order", "field_id"),
                "unique_together": {("calendar_view", "field")},
            },
        ),
        migrations.AddField(
            model_name="calendarview",
            name="field_options",
            field=models.ManyToManyField(
                through="database.CalendarViewFieldOptions", to="database.Field"
            ),
        ),
    ]
