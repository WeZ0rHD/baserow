import pytest

from baserow.contrib.builder.application_types import BuilderApplicationType
from baserow.core.registries import ImportExportConfig


@pytest.mark.django_db
def test_builder_custom_css_and_js_export_import(data_fixture):
    """
    Ensure the custom code of the application is exported and imported with it.
    """

    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    builder = data_fixture.create_builder_application(user=user, workspace=workspace)
    builder.custom_css = "body { color: red; }"
    builder.custom_js = "console.log('hello')"
    builder.save()

    config = ImportExportConfig(include_permission_data=True)
    serialized = BuilderApplicationType().export_serialized(builder, config)

    assert serialized["custom_css"] == "body { color: red; }"
    assert serialized["custom_js"] == "console.log('hello')"

    new_builder = BuilderApplicationType().import_serialized(
        workspace, serialized, config, {}
    )

    assert new_builder.custom_css == "body { color: red; }"
    assert new_builder.custom_js == "console.log('hello')"


@pytest.mark.django_db
def test_builder_custom_code_update_via_service(data_fixture):
    from baserow.core.handler import CoreHandler

    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    builder = data_fixture.create_builder_application(user=user, workspace=workspace)

    CoreHandler().update_application(
        user,
        builder,
        custom_css=".hero { display: none; }",
        custom_js="window.alert('hi')",
    )

    builder.refresh_from_db()

    assert builder.custom_css == ".hero { display: none; }"
    assert builder.custom_js == "window.alert('hi')"
