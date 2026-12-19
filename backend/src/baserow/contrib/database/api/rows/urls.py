from django.urls import re_path

from .views import (
    BatchDeleteRowsView,
    BatchRowsView,
    DataScanView,
    RowAdjacentView,
    RowCommentItemView,
    RowCommentView,
    RowHistoryView,
    RowMoveView,
    RowNamesView,
    RowsView,
    RowView,
)

app_name = "baserow.contrib.database.api.rows"

urlpatterns = [
    re_path(r"table/(?P<table_id>[0-9]+)/$", RowsView.as_view(), name="list"),
    re_path(
        r"table/(?P<table_id>[0-9]+)/(?P<row_id>[0-9]+)/$",
        RowView.as_view(),
        name="item",
    ),
    re_path(
        r"table/(?P<table_id>[0-9]+)/(?P<row_id>[0-9]+)/adjacent/$",
        RowAdjacentView.as_view(),
        name="adjacent",
    ),
    re_path(
        r"table/(?P<table_id>[0-9]+)/batch/$",
        BatchRowsView.as_view(),
        name="batch",
    ),
    re_path(
        r"table/(?P<table_id>[0-9]+)/batch-delete/$",
        BatchDeleteRowsView.as_view(),
        name="batch-delete",
    ),
    re_path(
        r"table/(?P<table_id>[0-9]+)/(?P<row_id>[0-9]+)/move/$",
        RowMoveView.as_view(),
        name="move",
    ),
    re_path(
        r"names/$",
        RowNamesView.as_view(),
        name="names",
    ),
    re_path(
        r"table/(?P<table_id>[0-9]+)/(?P<row_id>[0-9]+)/history/$",
        RowHistoryView.as_view(),
        name="history",
    ),
    re_path(
        r"table/(?P<table_id>[0-9]+)/data-scan/$",
        DataScanView.as_view(),
        name="data_scan",
    ),
    re_path(
        r"table/(?P<table_id>[0-9]+)/(?P<row_id>[0-9]+)/comments/$",
        RowCommentView.as_view(),
        name="comments",
    ),
    re_path(
        r"table/(?P<table_id>[0-9]+)/(?P<row_id>[0-9]+)/comments/(?P<comment_id>[0-9]+)/$",
        RowCommentItemView.as_view(),
        name="comment",
    ),
]
