import base64
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

from requests.exceptions import RequestException

import advocate
from advocate.exceptions import UnacceptableAddressException

from baserow.contrib.database.fields.models import DateField, TextField
from baserow.core.utils import ChildProgressBuilder

from .exceptions import SyncError
from .models import JiraDataSync
from .registries import DataSyncProperty, DataSyncType

PAGE_SIZE = 100


class JiraIssueKeyProperty(DataSyncProperty):
    @property
    def unique_primary(self) -> bool:
        return True

    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return TextField(name=self.name)


class JiraIssueSummaryProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class JiraIssueStatusProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class JiraIssueCreatedAtProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return DateField(name=self.name, date_format="ISO", date_include_time=True)


class JiraIssueAssigneeProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class JiraDataSyncType(DataSyncType):
    type = "jira"
    model_class = JiraDataSync
    allowed_fields = ["jira_url", "jira_email", "jira_token", "jira_project_key"]
    serializer_field_names = allowed_fields
    request_serializer_field_names = allowed_fields

    def get_properties(self, instance) -> List[DataSyncProperty]:
        return [
            JiraIssueKeyProperty("key", "Issue key"),
            JiraIssueSummaryProperty("summary", "Summary"),
            JiraIssueStatusProperty("status", "Status"),
            JiraIssueCreatedAtProperty("created", "Created at"),
            JiraIssueAssigneeProperty("assignee", "Assignee"),
        ]

    def _request(self, instance, path: str) -> Any:
        url = f"{instance.jira_url.rstrip('/')}{path}"
        credentials = base64.b64encode(
            f"{instance.jira_email}:{instance.jira_token}".encode()
        ).decode()
        try:
            response = advocate.get(
                url,
                headers={
                    "Authorization": f"Basic {credentials}",
                    "Accept": "application/json",
                },
                timeout=60,
            )
        except (RequestException, UnacceptableAddressException, ConnectionError):
            raise SyncError("The Jira API could not be reached.")

        if response.status_code in (401, 403):
            raise SyncError("The provided Jira credentials are not valid.")
        if not response.ok:
            raise SyncError("The Jira API didn't respond with an OK response code.")

        try:
            return response.json()
        except ValueError:
            raise SyncError("The Jira API did not return a valid response.")

    def get_all_rows(
        self,
        instance,
        progress_builder: Optional[ChildProgressBuilder] = None,
    ) -> List[Dict]:
        rows = []
        start_at = 0
        jql = f"project = {instance.jira_project_key} ORDER BY created ASC"
        while True:
            data = self._request(
                instance,
                "/rest/api/3/search?"
                + urlencode(
                    {"jql": jql, "startAt": start_at, "maxResults": PAGE_SIZE}
                ),
            )
            if not isinstance(data, dict):
                raise SyncError("The Jira API did not return a list of issues.")

            issues = data.get("issues", [])
            for issue in issues:
                fields = issue.get("fields") or {}
                status = fields.get("status") or {}
                assignee = fields.get("assignee") or {}
                rows.append(
                    {
                        "key": issue.get("key"),
                        "summary": fields.get("summary") or "",
                        "status": status.get("name") or "",
                        "created": fields.get("created"),
                        "assignee": assignee.get("displayName") or "",
                    }
                )

            start_at += len(issues)
            total = data.get("total", 0)
            if len(issues) < PAGE_SIZE or start_at >= total:
                break

        return rows
