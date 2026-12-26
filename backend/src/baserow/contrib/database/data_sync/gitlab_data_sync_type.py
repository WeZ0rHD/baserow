from typing import Any, Dict, List, Optional

from requests.exceptions import RequestException

from advocate.exceptions import UnacceptableAddressException
from baserow.contrib.database.fields.models import (
    DateField,
    LongTextField,
    NumberField,
    TextField,
)
from baserow.contrib.integrations.utils import get_http_request_function
from baserow.core.utils import ChildProgressBuilder

from .exceptions import SyncError
from .models import GitlabDataSync
from .registries import DataSyncProperty, DataSyncType

GITLAB_API_URL = "https://gitlab.com/api/v4"
PAGE_SIZE = 100


class GitlabIssueIidProperty(DataSyncProperty):
    @property
    def unique_primary(self) -> bool:
        return True

    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return NumberField(name=self.name)


class GitlabIssueTitleProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class GitlabIssueStateProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class GitlabIssueCreatedAtProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return DateField(name=self.name, date_format="ISO", date_include_time=True)


class GitlabIssueUrlProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return TextField(name=self.name)


class GitlabIssueDescriptionProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return LongTextField(name=self.name)


class GitlabIssueAssigneeProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class GitlabDataSyncType(DataSyncType):
    type = "gitlab"
    model_class = GitlabDataSync
    allowed_fields = ["gitlab_token", "gitlab_project_id"]
    serializer_field_names = ["gitlab_project_id"]
    request_serializer_field_names = allowed_fields

    def get_properties(self, instance) -> List[DataSyncProperty]:
        return [
            GitlabIssueIidProperty("iid", "Issue number"),
            GitlabIssueTitleProperty("title", "Title"),
            GitlabIssueStateProperty("state", "State"),
            GitlabIssueCreatedAtProperty("created_at", "Created at"),
            GitlabIssueUrlProperty("web_url", "URL"),
            GitlabIssueDescriptionProperty("description", "Description"),
            GitlabIssueAssigneeProperty("assignee", "Assignee"),
        ]

    def _request(self, instance, path: str) -> Any:
        url = f"{GITLAB_API_URL}{path}"
        try:
            response = get_http_request_function()(
                "GET",
                url,
                headers={"PRIVATE-TOKEN": instance.gitlab_token},
                timeout=60,
            )
        except (RequestException, UnacceptableAddressException, ConnectionError):
            raise SyncError("The GitLab API could not be reached.")

        if response.status_code == 401:
            raise SyncError("The provided GitLab token is not valid.")
        if response.status_code == 404:
            raise SyncError("The provided GitLab project does not exist.")
        if not response.ok:
            raise SyncError(
                "The GitLab API didn't respond with an OK response code."
            )

        try:
            return response.json()
        except ValueError:
            raise SyncError("The GitLab API did not return a valid response.")

    def get_all_rows(
        self,
        instance,
        progress_builder: Optional[ChildProgressBuilder] = None,
    ) -> List[Dict]:
        rows = []
        page = 1
        while True:
            issues = self._request(
                instance,
                f"/projects/{instance.gitlab_project_id}/issues"
                f"?per_page={PAGE_SIZE}&page={page}",
            )
            if not isinstance(issues, list):
                raise SyncError("The GitLab API did not return a list of issues.")

            for issue in issues:
                assignee = issue.get("assignee")
                rows.append(
                    {
                        "iid": issue.get("iid"),
                        "title": issue.get("title") or "",
                        "state": issue.get("state") or "",
                        "created_at": issue.get("created_at"),
                        "web_url": issue.get("web_url") or "",
                        "description": issue.get("description") or "",
                        "assignee": assignee.get("username") if assignee else "",
                    }
                )

            if len(issues) < PAGE_SIZE:
                break
            page += 1

        return rows
