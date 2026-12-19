from django.urls import re_path

from .views import TimelineViewView

app_name = "baserow.contrib.database.api.views.timeline"

urlpatterns = [
    re_path(r"(?P<view_id>[0-9]+)/$", TimelineViewView.as_view(), name="list"),
]
