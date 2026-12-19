import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("database", "0211_calendarview"),
    ]

    operations = [
        migrations.CreateModel(
            name="TimelineView",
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
                    "end_date_field",
                    models.ForeignKey(
                        blank=True,
                        help_text="References the date field used as the end of the "
                        "timeline bars.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="timeline_view_end_date_field",
                        to="database.field",
                    ),
                ),
                (
                    "start_date_field",
                    models.ForeignKey(
                        blank=True,
                        help_text="References the date field used as the start of the "
                        "timeline bars.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="timeline_view_start_date_field",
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
            name="TimelineViewFieldOptions",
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
                    "field",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="database.field"
                    ),
                ),
                (
                    "timeline_view",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="database.timelineview",
                    ),
                ),
            ],
            options={
                "ordering": ("order", "field_id"),
                "unique_together": {("timeline_view", "field")},
            },
        ),
        migrations.AddField(
            model_name="timelineview",
            name="field_options",
            field=models.ManyToManyField(
                through="database.TimelineViewFieldOptions", to="database.Field"
            ),
        ),
    ]
