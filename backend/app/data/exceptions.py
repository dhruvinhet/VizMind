"""Structured data intelligence errors."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DataIssue(BaseModel):
    """One stable, machine-readable data analysis issue."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: NonEmptyString
    message: NonEmptyString
    affected_fields: tuple[NonEmptyString, ...] = Field(default_factory=tuple)


class DataIntelligenceError(Exception):
    """Base exception containing one or more structured issues."""

    def __init__(self, issues: tuple[DataIssue, ...]) -> None:
        if not issues:
            raise ValueError("DataIntelligenceError requires at least one issue")
        self.issues = issues
        super().__init__("; ".join(issue.message for issue in issues))


class UnsupportedFileTypeError(DataIntelligenceError):
    """Raised when no deterministic loader supports the file extension."""


class EmptyDatasetError(DataIntelligenceError):
    """Raised when a source has no columns or data rows."""


class DuplicateColumnsError(DataIntelligenceError):
    """Raised when source column names are not unique."""


class InvalidEncodingError(DataIntelligenceError):
    """Raised for unknown or incompatible source encodings."""


class MalformedDataError(DataIntelligenceError):
    """Raised when a supported textual source cannot be parsed."""


class CorruptedExcelError(DataIntelligenceError):
    """Raised when an Excel workbook or sheet cannot be read."""
