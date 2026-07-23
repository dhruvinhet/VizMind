"""Immutable dataset provenance metadata."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DatasetMetadata(BaseModel):
    """Deterministic source and loader provenance for a dataset."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    created_at: datetime
    loader: Literal["csv", "excel", "json"]
    format: Literal["csv", "xlsx", "json"]
    checksum: NonEmptyString
    file_size: int = Field(ge=0)
    encoding: str | None = None
    sheet_name: str | None = None
    analysis_version: Literal["1.0"] = "1.0"
