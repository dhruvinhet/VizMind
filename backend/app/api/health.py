"""Sprint 9 health and version transport endpoints."""

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request

from app.api.dependencies import ApiDependencies, get_api_dependencies
from app.api.responses import (
    ApiResponse,
    HealthData,
    ResponseMetadata,
    VersionData,
    success_response,
)

router = APIRouter(tags=["system"])


@router.get("/health", response_model=ApiResponse[HealthData])
def health_check(
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[HealthData]:
    """Return framework readiness and registered orchestration capabilities."""
    data = HealthData(
        framework_version=dependencies.framework_version,
        available_renderers=tuple(
            name.value for name in dependencies.available_renderers
        ),
        registered_workflow_stages=tuple(
            stage.value
            for stage in dependencies.workflow_engines[
                dependencies.available_renderers[0]
            ].pipeline.stage_names
        ),
    )
    return success_response(data, _metadata(request, dependencies))


@router.get("/version", response_model=ApiResponse[VersionData])
def version(
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[VersionData]:
    """Return the stable REST and framework versions."""
    return success_response(
        VersionData(
            service=dependencies.service_name,
            framework_version=dependencies.framework_version,
        ),
        _metadata(request, dependencies),
    )


def _metadata(
    request: Request,
    dependencies: ApiDependencies,
) -> ResponseMetadata:
    return ResponseMetadata(
        request_id=cast(str, request.state.request_id),
        framework_version=dependencies.framework_version,
    )
