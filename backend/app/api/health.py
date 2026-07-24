"""Liveness, readiness, health, and version transport endpoints."""

import asyncio
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.dependencies import ApiDependencies, get_api_dependencies
from app.api.responses import (
    ApiResponse,
    HealthData,
    ResponseMetadata,
    VersionData,
    success_response,
)

router = APIRouter(tags=["system"])


@router.get("/live", response_model=ApiResponse[HealthData])
def liveness(
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[HealthData]:
    """Report process liveness without calling external dependencies."""
    return success_response(
        _health_data(dependencies, {"application": True}),
        _metadata(request, dependencies),
    )


@router.get("/ready", response_model=ApiResponse[HealthData])
@router.get("/health", response_model=ApiResponse[HealthData])
async def readiness(
    request: Request,
    response: Response,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[HealthData]:
    """Report actual provider and storage readiness with a bounded timeout."""
    storage_ready = (
        dependencies.storage.health_check()
        if dependencies.storage is not None
        else True
    )
    provider_ready = True
    if dependencies.provider is not None:
        try:
            async with asyncio.timeout(dependencies.health_check_timeout_seconds):
                provider_ready = await dependencies.provider.health_check()
        except TimeoutError:
            provider_ready = False
    states = {"provider": provider_ready, "storage": storage_ready}
    if not all(states.values()):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return success_response(
        _health_data(dependencies, states),
        _metadata(request, dependencies),
    )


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


def _health_data(
    dependencies: ApiDependencies,
    states: dict[str, bool],
) -> HealthData:
    return HealthData(
        status="healthy" if all(states.values()) else "degraded",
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
        dependencies=states,
    )


def _metadata(
    request: Request,
    dependencies: ApiDependencies,
) -> ResponseMetadata:
    return ResponseMetadata(
        request_id=cast(str, request.state.request_id),
        framework_version=dependencies.framework_version,
    )
