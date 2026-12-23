from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile

import pytest
from openpyxl import Workbook

from baserow.contrib.integrations.core.utils import read_excel_rows
from baserow.core.user_files.handler import UserFileHandler
from baserow.test_utils.pytest_conftest import FakeDispatchContext


def _create_excel_user_file(user, tmpdir):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "People"
    sheet.append(["name", "age"])
    sheet.append(["Alice", 30])
    sheet.append(["Bob", 25])
    other = workbook.create_sheet("Other")
    other.append(["x"])
    other.append([1])
    buffer = BytesIO()
    workbook.save(buffer)
    file = SimpleUploadedFile("people.xlsx", buffer.getvalue())
    return UserFileHandler().upload_user_file(user, "people", file)


@pytest.mark.django_db
def test_read_excel_rows(data_fixture, tmpdir):
    user = data_fixture.create_user()
    user_file = _create_excel_user_file(user, tmpdir)

    assert read_excel_rows(user_file) == [
        {"name": "Alice", "age": 30},
        {"name": "Bob", "age": 25},
    ]
    assert read_excel_rows(user_file, "Other") == [{"x": 1}]
    assert read_excel_rows(None) == []


@pytest.mark.django_db
def test_excel_reader_service_dispatch(data_fixture, tmpdir):
    user = data_fixture.create_user()
    user_file = _create_excel_user_file(user, tmpdir)
    service = data_fixture.create_excel_reader_service(file=user_file, sheet_name="''")

    dispatch_result = service.get_type().dispatch(service, FakeDispatchContext())

    assert dispatch_result.data == {
        "results": [
            {"name": "Alice", "age": 30},
            {"name": "Bob", "age": 25},
        ],
        "has_next_page": False,
    }


@pytest.mark.django_db
def test_excel_reader_service_dispatch_without_file(data_fixture):
    service = data_fixture.create_excel_reader_service(sheet_name="''")

    dispatch_result = service.get_type().dispatch(service, FakeDispatchContext())

    assert dispatch_result.data == {"results": [], "has_next_page": False}
