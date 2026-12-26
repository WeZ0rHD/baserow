from typing import Any, Dict, List, Optional

from requests.exceptions import RequestException

from advocate.exceptions import UnacceptableAddressException
from baserow.contrib.database.fields.models import (
    BooleanField,
    DateField,
    LongTextField,
    NumberField,
    TextField,
)
from baserow.contrib.integrations.utils import get_http_request_function
from baserow.core.utils import ChildProgressBuilder

from .exceptions import SyncError
from .models import BaserowDataSync
from .registries import DataSyncProperty, DataSyncType

# Mapping of the remote Baserow field types to the local Baserow field models.
# Unknown types fall back to a single line text field.
BASEROW_FIELD_TYPE_MAPPING = {
    "text": TextField,
    "long_text": LongTextField,
    "url": TextField,
    "email": TextField,
    "phone_number": TextField,
    "number": NumberField,
    "rating": NumberField,
    "duration": TextField,
    "boolean": BooleanField,
    "date": DateField,
    "single_select": TextField,
    "multiple_select": TextField,
    "link_row": TextField,
    "file": TextField,
}

PAGE_SIZE = 200


class BaserowDataSyncProperty(DataSyncProperty):
    def __init__(self, key, name, remote_type, initially_selected=True):
        super().__init__(key, name, initially_selected=initially_selected)
        self.remote_type = remote_type

    @property
    def unique_primary(self) -> bool:
        return self.key == "id"

    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        field_model = BASEROW_FIELD_TYPE_MAPPING.get(self.remote_type, TextField)
        return field_model(name=self.name)


class BaserowDataSyncType(DataSyncType):
    type = "baserow"
    model_class = BaserowDataSync
    allowed_fields = ["baserow_url", "baserow_token", "baserow_table_id"]
    serializer_field_names = ["baserow_url", "baserow_table_id"]
    request_serializer_field_names = allowed_fields

    def _request(self, instance, path: str) -> Any:
        """
        Performs an authenticated GET request on the remote Baserow instance.

        :param instance: The data sync instance holding the connection settings.
        :param path: The API path, for example
            `/api/database/rows/table/1/?size=200`.
        :raises SyncError: If the remote can't be reached or answers with an error.
        :return: The decoded JSON response.
        """

        url = f"{instance.baserow_url.rstrip('/')}{path}"
        try:
            response = get_http_request_function()(
                "GET",
                url,
                headers={"Authorization": f"Token {instance.baserow_token}"},
                timeout=60,
            )
        except (RequestException, UnacceptableAddressException, ConnectionError):
            raise SyncError("The provided Baserow URL could not be reached.")

        if response.status_code == 401 or response.status_code == 403:
            raise SyncError("The provided token is not valid for this Baserow.")
        if not response.ok:
            raise SyncError(
                "The request to the Baserow instance didn't respond with an OK "
                "response code."
            )

        try:
            return response.json()
        except ValueError:
            raise SyncError("The Baserow instance did not return a valid response.")

    @staticmethod
    def _prepare_value(value: Any) -> Any:
        """
        Converts a remote Baserow value into a value that can be stored in the
        local field.
        """

        if isinstance(value, dict):
            return value.get("value", "")
        if isinstance(value, list):
            return ", ".join(
                str(item.get("value", item)) if isinstance(item, dict) else str(item)
                for item in value
            )
        return value

    def get_properties(self, instance) -> List[DataSyncProperty]:
        remote_fields = self._request(
            instance, f"/api/database/fields/table/{instance.baserow_table_id}/"
        )
        properties = [BaserowDataSyncProperty("id", "ID", "number")]
        properties += [
            BaserowDataSyncProperty(
                f"field_{remote_field['id']}",
                remote_field["name"],
                remote_field["type"],
            )
            for remote_field in remote_fields
        ]
        return properties

    def get_all_rows(
        self,
        instance,
        progress_builder: Optional[ChildProgressBuilder] = None,
    ) -> List[Dict]:
        rows = []
        page = 1
        while True:
            data = self._request(
                instance,
                f"/api/database/rows/table/{instance.baserow_table_id}/"
                f"?size={PAGE_SIZE}&page={page}",
            )
            results = data.get("results", [])
            for row in results:
                rows.append(
                    {
                        key: self._prepare_value(value)
                        for key, value in row.items()
                    }
                )
            if len(results) < PAGE_SIZE:
                break
            page += 1

        return rows
