from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ListRowsInput(BaseModel):
    table_id: int = Field(..., description="The ID of the table to list rows from.")
    search: str | None = Field(None, description="Optional search term to filter rows.")
    page: int = Field(1, description="Page number (1-based).")
    size: int = Field(100, description="Maximum number of rows to return.")


class CreateRowsInput(BaseModel):
    table_id: int = Field(..., description="The ID of the table to create rows in.")
    rows: list[dict] = Field(
        ...,
        description=(
            "List of rows to create. Each row is an object mapping field name to value."
        ),
    )


class RowUpdateSpec(BaseModel):
    """A row to update: id is required, extra keys are field name → new value."""

    model_config = ConfigDict(extra="allow")

    id: int = Field(..., description="The row ID.")


class UpdateRowsInput(BaseModel):
    table_id: int = Field(..., description="The ID of the table containing the rows.")
    rows: list[RowUpdateSpec] = Field(
        ...,
        description=(
            "List of rows to update. Each row must have 'id' "
            "plus the field names and their new values."
        ),
    )


class DeleteRowsInput(BaseModel):
    table_id: int = Field(..., description="The ID of the table to delete rows from.")
    row_ids: list[int] = Field(..., description="List of row IDs to delete.")


class GetRowInput(BaseModel):
    table_id: int = Field(..., description="The ID of the table.")
    row_id: int = Field(..., description="The ID of the row to get.")


class SearchRowsInput(BaseModel):
    table_id: int = Field(..., description="The ID of the table.")
    search: str = Field(..., description="The text to search across all fields.")
    page: int = Field(1, description="The page number (starts at 1).")
    size: int = Field(100, description="The number of rows per page (max 200).")

class GetRowHistoryInput(BaseModel):
    table_id: int = Field(..., description='The ID of the table.')
    row_id: int = Field(..., description='The ID of the row.')


class ListRowCommentsInput(BaseModel):
    table_id: int = Field(..., description='The ID of the table.')
    row_id: int = Field(..., description='The ID of the row.')


class CreateRowCommentInput(BaseModel):
    table_id: int = Field(..., description='The ID of the table.')
    row_id: int = Field(..., description='The ID of the row.')
    message: str = Field(..., description='The content of the comment.')


class DeleteRowCommentInput(BaseModel):
    comment_id: int = Field(..., description='The ID of the comment.')


class UpdateRowCommentInput(BaseModel):
    comment_id: int = Field(..., description='The ID of the comment.')
    message: str = Field(..., description='The new content of the comment.')


class GetRowCommentInput(BaseModel):
    comment_id: int = Field(..., description='The ID of the comment.')
