"""Service health endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.config.settings import Settings
from app.dependencies.providers import get_settings
from app.models.health import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health_check(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    """Return the current service health and identity."""
    return HealthResponse(
        status="healthy",
        service=settings.service_name,
        version=settings.version,
    )
