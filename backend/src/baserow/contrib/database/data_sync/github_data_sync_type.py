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
from .models import GithubDataSync
from .registries import DataSyncProperty, DataSyncType

GITHUB_API_URL = "https://api.github.com"
PAGE_SIZE = 100


class GithubIssueNumberProperty(DataSyncProperty):
    @property
    def unique_primary(self) -> bool:
        return True

    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return NumberField(name=self.name)


class GithubIssueTitleProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class GithubIssueStateProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class GithubIssueCreatedAtProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return DateField(name=self.name, date_format="ISO", date_include_time=True)


class GithubIssueUrlProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return True

    def to_baserow_field(self):
        return TextField(name=self.name)


class GithubIssueBodyProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return LongTextField(name=self.name)


class GithubIssueAssigneeProperty(DataSyncProperty):
    @property
    def immutable_properties(self) -> bool:
        return False

    def to_baserow_field(self):
        return TextField(name=self.name)


class GithubDataSyncType(DataSyncType):
    type = "github"
    model_class = GithubDataSync
    allowed_fields = ["github_token", "github_repository"]
    serializer_field_names = ["github_repository"]
    request_serializer_field_names = allowed_fields

    def get_properties(self, instance) -> List[DataSyncProperty]:
        return [
            GithubIssueNumberProperty("number", "Issue number"),
            GithubIssueTitleProperty("title", "Title"),
            GithubIssueStateProperty("state", "State"),
            GithubIssueCreatedAtProperty("created_at", "Created at"),
            GithubIssueUrlProperty("html_url", "URL"),
            GithubIssueBodyProperty("body", "Description"),
            GithubIssueAssigneeProperty("assignee", "Assignee"),
        ]

    def _request(self, instance, path: str) -> Any:
        url = f"{GITHUB_API_URL}{path}"
        try:
            response = get_http_request_function()(
                "GET",
                url,
                headers={
                    "Authorization": f"Bearer {instance.github_token}",
                    "Accept": "application/vnd.github+json",
                },
                timeout=60,
            )
        except (RequestException, UnacceptableAddressException, ConnectionError):
            raise SyncError("The GitHub API could not be reached.")

        if response.status_code == 401 or response.status_code == 403:
            raise SyncError("The provided GitHub token is not valid.")
        if response.status_code == 404:
            raise SyncError("The provided GitHub repository does not exist.")
        if not response.ok:
            raise SyncError(
                "The GitHub API didn't respond with an OK response code."
            )

        try:
            return response.json()
        except ValueError:
            raise SyncError("The GitHub API did not return a valid response.")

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
                f"/repos/{instance.github_repository}/issues"
                f"?state=all&per_page={PAGE_SIZE}&page={page}",
            )
            if not isinstance(issues, list):
                raise SyncError("The GitHub API did not return a list of issues.")

            raw_count = len(issues)
            # The issues endpoint also returns pull requests, skip them.
            issues = [issue for issue in issues if "pull_request" not in issue]

            for issue in issues:
                assignee = issue.get("assignee")
                rows.append(
                    {
                        "number": issue.get("number"),
                        "title": issue.get("title") or "",
                        "state": issue.get("state") or "",
                        "created_at": issue.get("created_at"),
                        "html_url": issue.get("html_url") or "",
                        "body": issue.get("body") or "",
                        "assignee": assignee.get("login") if assignee else "",
                    }
                )

            if raw_count < PAGE_SIZE:
                break
            page += 1

        return rows
