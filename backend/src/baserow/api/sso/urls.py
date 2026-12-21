from django.urls import re_path

from .views import SSOAuthorizeView, SSOCallbackView

app_name = "baserow.api.sso"

urlpatterns = [
    re_path(
        r"(?P<workspace_id>[0-9]+)/authorize/$",
        SSOAuthorizeView.as_view(),
        name="authorize",
    ),
    re_path(r"callback/$", SSOCallbackView.as_view(), name="callback"),
]
