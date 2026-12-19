import json
from typing import TYPE_CHECKING, List, Optional

from django.http import HttpRequest

from baserow.core.services.dispatch_context import DispatchContext
from baserow.core.services.utils import ServiceAdhocRefinements

if TYPE_CHECKING:
    from baserow.contrib.dashboard.widgets.models import Widget


class DashboardDispatchContext(DispatchContext):
    own_properties = [
        "widget",
    ]

    def __init__(
        self,
        request: HttpRequest,
        widget: Optional["Widget"] = None,
    ):
        self.request = request
        self.widget = widget

        super().__init__()

    def range(self, service):
        offset, count = 0, None
        return [offset, count]

    def is_publicly_searchable(self):
        return False

    def search_query(self):
        return None

    def searchable_fields(self):
        return []

    def is_publicly_filterable(self):
        return self.filters() is not None

    def filters(self):
        """
        Returns the ad hoc filters provided in the query parameters of the request
        as a serialized dispatch filters object, or None if there is no filter.
        """

        filters = []
        for key, values in self.request.GET.lists():
            if not key.startswith("filter__"):
                continue
            try:
                _, field_part, filter_type = key.split("__", 2)
                field_id = int(field_part.replace("field_", ""))
            except ValueError:
                continue
            for value in values:
                filters.append(
                    {"field": field_id, "type": filter_type, "value": value}
                )

        if not filters:
            return None

        filter_type = (
            "OR" if self.request.GET.get("filter_type", "AND").upper() == "OR" else "AND"
        )
        return json.dumps({"filter_type": filter_type, "filters": filters})

    def is_publicly_sortable(self):
        return bool(self.request.GET.get("order_by", None))

    def sortings(self):
        return self.request.GET.get("order_by", None)

    def public_allowed_properties(self):
        return None

    def validate_filter_search_sort_fields(
        self, fields: List[str], refinement: ServiceAdhocRefinements
    ):
        # Every field of the dispatched table can be used as a refinement. Filters
        # and sortings only narrow or reorder the rows the data source already
        # exposes, they can't widen its access.
        return None
