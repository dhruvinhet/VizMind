"""Common API envelopes and strongly typed transport data models."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ApiResponseStatus(StrEnum):
    """Stable top-level API response outcomes."""

    SUCCESS = "success"
    ERROR = "error"


class ApiError(BaseModel):
    """Safe structured error returned by the transport layer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: NonEmptyString
    message: NonEmptyString
    field: str | None = None


class ResponseMetadata(BaseModel):
    """Transport metadata common to every Sprint 9 response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    request_id: NonEmptyString
    framework_version: NonEmptyString
    workflow_id: str | None = None


class ApiResponse[ResponseData](BaseModel):
    """Generic success/error envelope for all Sprint 9 endpoints."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: ApiResponseStatus
    data: ResponseData | None = None
    errors: tuple[ApiError, ...] = Field(default_factory=tuple)
    metadata: ResponseMetadata


class HealthData(BaseModel):
    """Framework readiness and registered capability information."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["healthy", "degraded"] = "healthy"
    framework_version: NonEmptyString
    available_renderers: tuple[NonEmptyString, ...]
    registered_workflow_stages: tuple[NonEmptyString, ...]
    dependencies: dict[NonEmptyString, bool] = Field(default_factory=dict)


class VersionData(BaseModel):
    """API and framework version information."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    service: NonEmptyString
    api_version: Literal["v2"] = "v2"
    framework_version: NonEmptyString


class UploadData(BaseModel):
    """Safe metadata for a temporarily stored dataset upload."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    upload_id: NonEmptyString
    filename: NonEmptyString
    format: Literal["csv", "xlsx", "json", "parquet"]
    size_bytes: int = Field(ge=0)
    checksum: NonEmptyString


class WorkflowData(BaseModel):
    """Serialized workflow context without live framework objects."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    workflow: dict[str, JsonValue]


class ArtifactData(BaseModel):
    """One workflow artifact returned by a retrieval endpoint."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    workflow_id: NonEmptyString
    artifact: dict[str, JsonValue]


def success_response[ResponseData](
    data: ResponseData,
    metadata: ResponseMetadata,
) -> ApiResponse[ResponseData]:
    """Build one consistent success envelope."""
    return ApiResponse(
        status=ApiResponseStatus.SUCCESS,
        data=data,
        metadata=metadata,
    )


def error_response(
    errors: tuple[ApiError, ...],
    metadata: ResponseMetadata,
) -> ApiResponse[None]:
    """Build one consistent error envelope."""
    return ApiResponse(
        status=ApiResponseStatus.ERROR,
        errors=errors,
        metadata=metadata,
    )
