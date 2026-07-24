"""Strongly typed Sprint 9 REST request models."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.rendering.adapter import RendererName

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Filename = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
]
UserQuery = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=4_000),
]
EncodingName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=64),
]
SheetName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
]
UploadIdentifier = Annotated[
    str,
    StringConstraints(pattern=r"^up_[a-f0-9]{24}$"),
]


class RendererSelection(BaseModel):
    """Explicit registered renderer selection for an API workflow."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    renderer: RendererName = RendererName.VEGA_LITE


class UploadRequest(BaseModel):
    """Validated metadata associated with one multipart upload."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    filename: Filename
    content_type: str | None = None


class WorkflowRequest(BaseModel):
    """Request to execute the complete workflow for an uploaded dataset."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    upload_id: UploadIdentifier
    user_query: UserQuery
    renderer: RendererSelection = Field(default_factory=RendererSelection)
    encoding: EncodingName = "utf-8"
    sheet_name: SheetName | None = None


class QueryRequest(BaseModel):
    """Concise query-oriented alias for complete workflow execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    upload_id: UploadIdentifier
    query: UserQuery
    renderer: RendererSelection = Field(default_factory=RendererSelection)
    encoding: EncodingName = "utf-8"
    sheet_name: SheetName | None = None
