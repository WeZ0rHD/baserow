from collections import defaultdict

import pytest

from baserow.contrib.builder.elements.models import GraphElement
from baserow.contrib.builder.elements.registries import element_type_registry
from baserow.contrib.builder.elements.service import ElementService
from baserow.core.utils import MirrorDict


@pytest.mark.django_db
def test_create_graph_element_with_defaults(data_fixture):
    user = data_fixture.create_user()
    page = data_fixture.create_builder_page(user=user)
    data_source = data_fixture.create_builder_local_baserow_list_rows_data_source(
        page=page
    )

    element = ElementService().create_element(
        user,
        element_type_registry.get("graph"),
        page=page,
        data_source_id=data_source.id,
    )

    assert element.chart_type == GraphElement.CHART_TYPES.BAR
    assert element.aggregation == GraphElement.AGGREGATIONS.COUNT
    assert element.category_property is None
    assert element.value_property is None
    assert element.data_source.id == data_source.id


@pytest.mark.django_db
def test_create_graph_element_with_configuration(data_fixture):
    user = data_fixture.create_user()
    page = data_fixture.create_builder_page(user=user)
    data_source = data_fixture.create_builder_local_baserow_list_rows_data_source(
        page=page
    )

    element = ElementService().create_element(
        user,
        element_type_registry.get("graph"),
        page=page,
        data_source_id=data_source.id,
        chart_type=GraphElement.CHART_TYPES.PIE,
        aggregation=GraphElement.AGGREGATIONS.SUM,
        category_property="field_1",
        value_property="field_2",
    )

    element.refresh_from_db()

    assert element.chart_type == GraphElement.CHART_TYPES.PIE
    assert element.aggregation == GraphElement.AGGREGATIONS.SUM
    assert element.category_property == "field_1"
    assert element.value_property == "field_2"


@pytest.mark.django_db
def test_update_graph_element(data_fixture):
    user = data_fixture.create_user()
    page = data_fixture.create_builder_page(user=user)
    graph_element = data_fixture.create_builder_graph_element(page=page)

    ElementService().update_element(
        user,
        graph_element,
        chart_type=GraphElement.CHART_TYPES.LINE,
        aggregation=GraphElement.AGGREGATIONS.AVG,
        value_property="field_3",
    )

    graph_element.refresh_from_db()

    assert graph_element.chart_type == GraphElement.CHART_TYPES.LINE
    assert graph_element.aggregation == GraphElement.AGGREGATIONS.AVG
    assert graph_element.value_property == "field_3"


@pytest.mark.django_db
def test_graph_element_import_export(data_fixture):
    user = data_fixture.create_user()
    page = data_fixture.create_builder_page(user=user)
    data_source = data_fixture.create_builder_local_baserow_list_rows_data_source(
        page=page
    )
    graph_element = data_fixture.create_builder_graph_element(
        page=page,
        data_source=data_source,
        chart_type=GraphElement.CHART_TYPES.PIE,
        aggregation=GraphElement.AGGREGATIONS.SUM,
        category_property="field_1",
        value_property="field_2",
    )
    graph_element_type = graph_element.get_type()

    exported = graph_element_type.export_serialized(graph_element)
    ElementService().delete_element(user, graph_element)
    assert GraphElement.objects.count() == 0

    id_mapping = defaultdict(lambda: MirrorDict())
    imported = graph_element_type.import_serialized(page, exported, id_mapping)

    assert imported.chart_type == GraphElement.CHART_TYPES.PIE
    assert imported.aggregation == GraphElement.AGGREGATIONS.SUM
    assert imported.category_property == "field_1"
    assert imported.value_property == "field_2"
    assert imported.data_source_id == data_source.id
