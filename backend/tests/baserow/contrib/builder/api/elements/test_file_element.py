from collections import defaultdict

from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

import pytest
from rest_framework.status import HTTP_200_OK

from baserow.api.user_files.serializers import UserFileSerializer
from baserow.contrib.builder.elements.element_types import FileElementType
from baserow.contrib.builder.elements.models import FileElement
from baserow.contrib.builder.elements.service import ElementService
from baserow.core.user_files.handler import UserFileHandler
from baserow.core.utils import MirrorDict


def _upload_text_file(user, tmpdir, name="test.txt", content=b"hello there"):
    storage = FileSystemStorage(location=str(tmpdir), base_url="http://localhost")
    file = SimpleUploadedFile(name, content)
    return UserFileHandler().upload_user_file(user, "test", file, storage=storage)


@pytest.mark.django_db
def test_get_file_element(api_client, data_fixture, tmpdir):
    user, token = data_fixture.create_user_and_token()
    user_file = _upload_text_file(user, tmpdir)

    file_element = data_fixture.create_builder_file_element(user, file=user_file)

    url = reverse(
        "api:builder:element:list", kwargs={"page_id": file_element.page.id}
    )
    response = api_client.get(
        url,
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 200

    [file_element_returned] = response.json()

    assert file_element_returned["file"]["name"] == file_element.file.name


@pytest.mark.django_db
def test_create_file_element_with_any_file_type(api_client, data_fixture, tmpdir):
    """
    Unlike the image element, the file element accepts any file type.
    """

    user, token = data_fixture.create_user_and_token()
    page = data_fixture.create_builder_page(user=user)
    user_file = _upload_text_file(user, tmpdir)

    url = reverse("api:builder:element:list", kwargs={"page_id": page.id})
    response = api_client.post(
        url,
        {
            "type": FileElementType.type,
            "file": UserFileSerializer(user_file).data,
            "file_source_type": FileElement.FILE_SOURCE_TYPES.UPLOAD,
            "label": "'Download'",
        },
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    response_json = response.json()
    assert response.status_code == 200
    assert response_json["file"]["name"] == user_file.name
    assert response_json["file_source_type"] == FileElement.FILE_SOURCE_TYPES.UPLOAD
    assert response_json["label"]["formula"] == "'Download'"


@pytest.mark.django_db
def test_file_is_not_deleted_when_not_explicitly_set(
    api_client, data_fixture, tmpdir
):
    user, token = data_fixture.create_user_and_token()
    page = data_fixture.create_builder_page(user=user)
    user_file = _upload_text_file(user, tmpdir)

    element = data_fixture.create_builder_file_element(
        user, file=user_file, page=page
    )

    assert element.file is not None

    url = reverse("api:builder:element:item", kwargs={"element_id": element.id})
    response = api_client.patch(
        url,
        {"label": "'something'"},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == HTTP_200_OK
    assert response.json()["file"] is not None

    element.refresh_from_db()

    assert element.file is not None


@pytest.mark.django_db
def test_file_can_be_deleted(api_client, data_fixture, tmpdir):
    user, token = data_fixture.create_user_and_token()
    page = data_fixture.create_builder_page(user=user)
    user_file = _upload_text_file(user, tmpdir)

    element = data_fixture.create_builder_file_element(
        user, file=user_file, page=page
    )

    url = reverse("api:builder:element:item", kwargs={"element_id": element.id})
    response = api_client.patch(
        url,
        {"file": None},
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == HTTP_200_OK
    assert response.json()["file"] is None

    element.refresh_from_db()

    assert element.file is None


@pytest.mark.django_db
def test_file_element_import_export(data_fixture, tmpdir):
    user = data_fixture.create_user()
    page = data_fixture.create_builder_page(user=user)
    user_file = _upload_text_file(user, tmpdir)

    file_element = data_fixture.create_builder_file_element(
        page=page,
        file=user_file,
        file_source_type=FileElement.FILE_SOURCE_TYPES.URL,
        label="'My file'",
    )
    file_element_type = file_element.get_type()

    exported = file_element_type.export_serialized(file_element)
    ElementService().delete_element(user, file_element)
    assert FileElement.objects.count() == 0

    id_mapping = defaultdict(lambda: MirrorDict())
    imported = file_element_type.import_serialized(page, exported, id_mapping)

    assert imported.file_source_type == FileElement.FILE_SOURCE_TYPES.URL
    assert imported.file is not None
    assert imported.file.name == user_file.name
    assert imported.label == exported["label"]
