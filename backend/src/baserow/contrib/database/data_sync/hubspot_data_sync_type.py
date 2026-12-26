from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

from requests.exceptions import RequestException

from advocate.exceptions import UnacceptableAddressException
from baserow.contrib.database.fields.models import DateField, TextField
from baserow.contrib.integrations.utils import get_http_request_function
from baserow.core.utils import ChildProgressBuilder

from .exceptions import SyncError
from .models import HubspotDataSync
from .registries import DataSyncProperty, DataSyncType

HUBSPOT_API_URL = "https://api.hubapi.com"
PAGE_SIZE = 100
CONTACT_PROPERTIES = ["email", "firstname", "lastname", "createdate", "lastmodifieddate"]


class HubspotContactIdProperty(DataSyncProperty):
    @property
    def unique_primary(self) -> bool:
        return True

    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return TextField(name=self.name)


class HubspotContactTextProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class HubspotContactDateProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return DateField(name=self.name, date_format="ISO", date_include_time=True)


class HubspotDataSyncType(DataSyncType):
    type = "hubspot"
    model_class = HubspotDataSync
    allowed_fields = ["hubspot_token"]
    serializer_field_names = []
    request_serializer_field_names = allowed_fields

    def get_properties(self, instance) -> List[DataSyncProperty]:
        return [
            HubspotContactIdProperty("id", "Contact id"),
            HubspotContactTextProperty("email", "Email"),
            HubspotContactTextProperty("firstname", "First name"),
            HubspotContactTextProperty("lastname", "Last name"),
            HubspotContactDateProperty("createdate", "Created at"),
            HubspotContactDateProperty("lastmodifieddate", "Updated at"),
        ]

    def _request(self, instance, path: str) -> Any:
        url = f"{HUBSPOT_API_URL}{path}"
        try:
            response = get_http_request_function()(
                "GET",
                url,
                headers={"Authorization": f"Bearer {instance.hubspot_token}"},
                timeout=60,
            )
        except (RequestException, UnacceptableAddressException, ConnectionError):
            raise SyncError("The HubSpot API could not be reached.")

        if response.status_code == 401:
            raise SyncError("The provided HubSpot token is not valid.")
        if not response.ok:
            raise SyncError(
                "The HubSpot API didn't respond with an OK response code."
            )

        try:
            return response.json()
        except ValueError:
            raise SyncError("The HubSpot API did not return a valid response.")

    def get_all_rows(
        self,
        instance,
        progress_builder: Optional[ChildProgressBuilder] = None,
    ) -> List[Dict]:
        rows = []
        after = None
        while True:
            params = [("limit", PAGE_SIZE), ("properties", ",".join(CONTACT_PROPERTIES))]
            if after:
                params.append(("after", after))
            data = self._request(
                instance,
                f"/crm/v3/objects/contacts?{urlencode(params)}",
            )
            if not isinstance(data, dict):
                raise SyncError("The HubSpot API did not return a list of contacts.")

            results = data.get("results", [])
            for contact in results:
                properties = contact.get("properties") or {}
                rows.append(
                    {
                        "id": contact.get("id"),
                        **{
                            prop: properties.get(prop) or ""
                            for prop in CONTACT_PROPERTIES
                        },
                    }
                )

            after = (data.get("paging") or {}).get("next", {}).get("after")
            if not after or len(results) == 0:
                break

        return rows
