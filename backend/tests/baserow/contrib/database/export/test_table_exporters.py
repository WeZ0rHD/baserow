import json
from io import BytesIO
from xml.etree import ElementTree

import pytest
from openpyxl import load_workbook

from baserow.contrib.database.export.handler import ExportHandler
from baserow.contrib.database.rows.handler import RowHandler
from baserow.core.storage import get_default_storage


def _create_table_with_rows(data_fixture):
    user = data_fixture.create_user()
    table = data_fixture.create_database_table(user=user)
    text_field = data_fixture.create_text_field(
        table=table, name="Name", primary=True
    )
    number_field = data_fixture.create_number_field(table=table, name="Amount")
    RowHandler().create_rows(
        user,
        table,
        [
            {text_field.db_column: "Alice", number_field.db_column: 10},
            {text_field.db_column: "Bob & <Co>", number_field.db_column: 20},
        ],
    )
    return user, table


def _export_and_read(user, table, exporter_type):
    job = ExportHandler.create_pending_export_job(
        user, table, None, {"exporter_type": exporter_type}
    )
    ExportHandler.run_export_job(job)
    job.refresh_from_db()
    storage = get_default_storage()
    with storage.open(
        ExportHandler.export_file_path(job.exported_file_name), "rb"
    ) as file:
        return job, file.read()


@pytest.mark.django_db
def test_json_table_export(data_fixture):
    user, table = _create_table_with_rows(data_fixture)

    job, content = _export_and_read(user, table, "json")

    assert job.exporter_type == "json"
    data = json.loads(content)
    assert len(data) == 2
    assert data[0]["Name"] == "Alice"
    assert data[0]["Amount"] == 10
    assert data[1]["Name"] == "Bob & <Co>"


@pytest.mark.django_db
def test_xml_table_export(data_fixture):
    user, table = _create_table_with_rows(data_fixture)

    job, content = _export_and_read(user, table, "xml")

    assert job.exporter_type == "xml"
    root = ElementTree.fromstring(content)
    assert root.tag == "table"
    rows = root.findall("row")
    assert len(rows) == 2
    assert rows[0].findtext("Name") == "Alice"
    assert rows[1].findtext("Name") == "Bob & <Co>"
    assert rows[1].findtext("Amount") == "20"


@pytest.mark.django_db
def test_excel_table_export(data_fixture):
    user, table = _create_table_with_rows(data_fixture)

    job, content = _export_and_read(user, table, "excel")

    assert job.exporter_type == "excel"
    workbook = load_workbook(BytesIO(content))
    worksheet = workbook.active
    values = list(worksheet.values)
    assert values[0] == ("id", "Name", "Amount")
    assert len(values) == 3
    assert values[1][1] == "Alice"
    assert values[2][1] == "Bob & <Co>"
