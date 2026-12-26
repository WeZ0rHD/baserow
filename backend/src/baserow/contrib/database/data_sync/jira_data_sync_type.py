import base64
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

from requests.exceptions import RequestException

from advocate.exceptions import UnacceptableAddressException
from baserow.contrib.database.fields.models import DateField, TextField
from baserow.contrib.integrations.utils import get_http_request_function
from baserow.core.utils import ChildProgressBuilder

from .exceptions import SyncError
from .models import JiraDataSync
from .registries import DataSyncProperty, DataSyncType

PAGE_SIZE = 100
JIRA_FIELDS = "key,summary,status,created,assignee"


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
    serializer_field_names = ["jira_url", "jira_email", "jira_project_key"]
    request_serializer_field_names = allowed_fields

    def get_properties(self, instance) -> List[DataSyncProperty]:
        return [
            JiraIssueKeyProperty("key", "Issue key"),
            JiraIssueSummaryProperty("summary", "Summary"),
            JiraIssueStatusProperty("status", "Status"),
            JiraIssueCreatedAtProperty("created", "Created at"),
            JiraIssueAssigneeProperty("assignee", "Assignee"),
        ]

    def _send(self, instance, path: str):
        url = f"{instance.jira_url.rstrip('/')}{path}"
        credentials = base64.b64encode(
            f"{instance.jira_email}:{instance.jira_token}".encode()
        ).decode()
        try:
            return get_http_request_function()(
                "GET",
                url,
                headers={
                    "Authorization": f"Basic {credentials}",
                    "Accept": "application/json",
                },
                timeout=60,
            )
        except (RequestException, UnacceptableAddressException, ConnectionError):
            raise SyncError("The Jira API could not be reached.")

    def _decode(self, response) -> Any:
        if response.status_code in (401, 403):
            raise SyncError("The provided Jira credentials are not valid.")
        if not response.ok:
            raise SyncError("The Jira API didn't respond with an OK response code.")
        try:
            return response.json()
        except ValueError:
            raise SyncError("The Jira API did not return a valid response.")

    def _request(self, instance, path: str) -> Any:
        return self._decode(self._send(instance, path))

    @staticmethod
    def _extract_issues(issues: List[Dict]) -> List[Dict]:
        rows = []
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
        return rows

    def _get_all_rows_legacy(
        self, instance, jql: str, first_data: Any = None
    ) -> List[Dict]:
        rows: List[Dict] = []
        start_at = 0
        data = first_data
        while True:
            if data is None:
                data = self._request(
                    instance,
                    "/rest/api/3/search?"
                    + urlencode(
                        {
                            "jql": jql,
                            "startAt": start_at,
                            "maxResults": PAGE_SIZE,
                            "fields": JIRA_FIELDS,
                        }
                    ),
                )
            if not isinstance(data, dict):
                raise SyncError("The Jira API did not return a list of issues.")
            issues = data.get("issues", [])
            rows.extend(self._extract_issues(issues))
            start_at += len(issues)
            total = data.get("total", 0)
            if len(issues) < PAGE_SIZE or start_at >= total:
                break
            data = None
        return rows

    def _get_all_rows_enhanced(self, instance, jql: str) -> List[Dict]:
        """
        Jira Cloud removed the legacy `/rest/api/3/search` endpoint in favour
        of the enhanced JQL search endpoint which uses token based pagination.
        """

        rows: List[Dict] = []
        next_page_token = None
        while True:
            params = {
                "jql": jql,
                "maxResults": PAGE_SIZE,
                "fields": JIRA_FIELDS,
            }
            if next_page_token:
                params["nextPageToken"] = next_page_token
            data = self._request(
                instance, "/rest/api/3/search/jql?" + urlencode(params)
            )
            if not isinstance(data, dict):
                raise SyncError("The Jira API did not return a list of issues.")
            issues = data.get("issues", [])
            rows.extend(self._extract_issues(issues))
            next_page_token = data.get("nextPageToken")
            if data.get("isLast") or not next_page_token or not issues:
                break
        return rows

    def get_all_rows(
        self,
        instance,
        progress_builder: Optional[ChildProgressBuilder] = None,
    ) -> List[Dict]:
        jql = f"project = {instance.jira_project_key} ORDER BY created ASC"
        first_params = urlencode(
            {
                "jql": jql,
                "startAt": 0,
                "maxResults": PAGE_SIZE,
                "fields": JIRA_FIELDS,
            }
        )
        response = self._send(instance, f"/rest/api/3/search?{first_params}")
        if response.status_code == 410:
            return self._get_all_rows_enhanced(instance, jql)
        return self._get_all_rows_legacy(instance, jql, self._decode(response))
