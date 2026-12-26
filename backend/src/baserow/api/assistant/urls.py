from django.urls import path

from .observability import (
    AssistantChatExportView,
    AssistantUsageView,
    AssistantWorkspaceExportView,
)
from .views import (
    AssistantActionView,
    AssistantCancelView,
    AssistantChatsView,
    AssistantChatView,
    AssistantFeedbackView,
    AssistantModelsView,
    AssistantRegenerateView,
    AssistantReindexView,
)

app_name = "baserow.api.assistant"

urlpatterns = [
    path("models/", AssistantModelsView.as_view(), name="models"),
    path("index/", AssistantReindexView.as_view(), name="index"),
    path("chat/", AssistantChatsView.as_view(), name="list"),
    path(
        "chat/<uuid:chat_uuid>/messages/",
        AssistantChatView.as_view(),
        name="chat_messages",
    ),
    path(
        "chat/<uuid:chat_uuid>/regenerate/",
        AssistantRegenerateView.as_view(),
        name="regenerate",
    ),
    path(
        "chat/<uuid:chat_uuid>/cancel/",
        AssistantCancelView.as_view(),
        name="cancel",
    ),
    path(
        "chat/<uuid:chat_uuid>/actions/<int:tool_call_id>/<str:action>/",
        AssistantActionView.as_view(),
        name="action",
    ),
    path(
        "chat/<uuid:chat_uuid>/messages/<int:message_id>/feedback/",
        AssistantFeedbackView.as_view(),
        name="feedback",
    ),
    path("usage/", AssistantUsageView.as_view(), name="usage"),
    path("export/", AssistantWorkspaceExportView.as_view(), name="export"),
    path(
        "chat/<uuid:chat_uuid>/export/",
        AssistantChatExportView.as_view(),
        name="chat_export",
    ),
]
