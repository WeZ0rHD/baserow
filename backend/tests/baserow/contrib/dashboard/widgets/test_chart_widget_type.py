from django.contrib.contenttypes.models import ContentType

import pytest

from baserow.contrib.dashboard.widgets.models import ChartWidget
from baserow.contrib.dashboard.widgets.registries import widget_type_registry
from baserow.contrib.dashboard.widgets.service import WidgetService
from baserow.contrib.integrations.local_baserow.models import LocalBaserowAggregateRows


def test_chart_widget_type_registered():
    assert "chart" in widget_type_registry.get_types()


@pytest.mark.django_db
def test_create_chart_widget_creates_data_source(data_fixture):
    user = data_fixture.create_user()
    dashboard = data_fixture.create_dashboard_application(user=user)

    created_widget = WidgetService().create_widget(
        user, "chart", dashboard.id, title="My chart", description=""
    )

    assert isinstance(created_widget, ChartWidget)
    assert created_widget.data_source is not None
    assert (
        created_widget.data_source.service.content_type
        == ContentType.objects.get_for_model(LocalBaserowAggregateRows)
    )
    # The default chart type is a bar chart.
    assert created_widget.chart_type == "bar"
