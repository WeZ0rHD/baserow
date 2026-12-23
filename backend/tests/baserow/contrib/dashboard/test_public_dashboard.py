import pytest

from baserow.contrib.database.rows.handler import RowHandler


def _create_public_dashboard_with_widget(data_fixture, public=True):
    user = data_fixture.create_user()
    dashboard = data_fixture.create_dashboard_application(user=user)
    table = data_fixture.create_database_table(user=user)
    text_field = data_fixture.create_text_field(table=table, primary=True)
    RowHandler().create_rows(
        user,
        table,
        [{text_field.db_column: "a"}, {text_field.db_column: "b"}],
    )

    data_source = (
        data_fixture.create_dashboard_local_baserow_aggregate_rows_data_source(
            dashboard=dashboard
        )
    )
    # The integration authorized user is the one used to check permissions when the
    # service is dispatched.
    service = data_source.service
    service.integration.authorized_user = user
    service.integration.save()
    service.table = table
    service.field = text_field
    service.aggregation_type = "count"
    service.save()

    widget = data_fixture.create_summary_widget(
        dashboard=dashboard, data_source=data_source
    )

    dashboard.public = public
    dashboard.save()
    return dashboard, widget, text_field


@pytest.mark.django_db
def test_public_dashboard_endpoint(api_client, data_fixture):
    dashboard, widget, _ = _create_public_dashboard_with_widget(data_fixture)

    response = api_client.get(f"/api/dashboard/public/{dashboard.slug}/")

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["id"] == dashboard.id
    assert data["name"] == dashboard.name
    assert len(data["widgets"]) == 1
    assert data["widgets"][0]["id"] == widget.id
    assert data["widgets"][0]["type"] == "summary"
    assert data["widgets"][0]["data"].get("result") == "2", data["widgets"][0]["data"]


@pytest.mark.django_db
def test_public_dashboard_endpoint_not_public(api_client, data_fixture):
    dashboard, _, _ = _create_public_dashboard_with_widget(data_fixture, public=False)

    response = api_client.get(f"/api/dashboard/public/{dashboard.slug}/")

    assert response.status_code == 404
    assert response.json()["error"] == "ERROR_DASHBOARD_DOES_NOT_EXIST"


@pytest.mark.django_db
def test_public_dashboard_endpoint_with_filters(api_client, data_fixture):
    dashboard, _, text_field = _create_public_dashboard_with_widget(data_fixture)

    # Without filter, both rows are counted by the widget data source.
    response = api_client.get(f"/api/dashboard/public/{dashboard.slug}/")
    assert response.status_code == 200
    assert response.json()["widgets"][0]["data"]["result"] == "2"

    # With an ad hoc filter, only the matching row is counted.
    response = api_client.get(
        f"/api/dashboard/public/{dashboard.slug}/",
        {f"filter__field_{text_field.id}__contains": "a"},
    )
    assert response.status_code == 200
    widget_data = response.json()["widgets"][0]["data"]
    assert widget_data.get("result") == "1", widget_data


@pytest.mark.django_db
def test_dashboard_public_toggle_via_api(api_client, data_fixture):
    user, token = data_fixture.create_user_and_token()
    dashboard = data_fixture.create_dashboard_application(user=user)

    response = api_client.patch(
        f"/api/applications/{dashboard.id}/",
        {"public": True},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )
    assert response.status_code == 200, response.content
    dashboard.refresh_from_db()
    assert dashboard.public is True

    response = api_client.get(f"/api/dashboard/public/{dashboard.slug}/")
    assert response.status_code == 200, response.content


@pytest.mark.django_db
def test_public_dashboard_endpoint_without_branding_has_no_logo(
    api_client, data_fixture
):
    dashboard, _, _ = _create_public_dashboard_with_widget(data_fixture)

    response = api_client.get(f"/api/dashboard/public/{dashboard.slug}/")

    assert response.status_code == 200
    # No Baserow logo is ever shown: only a workspace-configured logo appears.
    assert response.json()["logo"] is None


@pytest.mark.django_db
def test_public_dashboard_endpoint_with_logo(api_client, data_fixture):
    from baserow.core.models import WorkspaceBranding

    dashboard, _, _ = _create_public_dashboard_with_widget(data_fixture)
    logo = data_fixture.create_user_file()
    WorkspaceBranding.objects.create(workspace=dashboard.workspace, logo=logo)

    response = api_client.get(f"/api/dashboard/public/{dashboard.slug}/")

    assert response.status_code == 200
    data = response.json()
    assert data["logo"]["name"] == logo.name
    assert data["logo"]["url"]
