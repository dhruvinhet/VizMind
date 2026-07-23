"""Top-level API router configuration."""

from fastapi import APIRouter

from app.api.health import router as health_router
from app.api.upload import router as upload_router
from app.api.v1.router import router as v1_router
from app.api.workflow import router as workflow_router

api_router = APIRouter(prefix="/api")
api_router.include_router(v1_router, prefix="/v1")

v2_router = APIRouter()
v2_router.include_router(health_router)
v2_router.include_router(upload_router)
v2_router.include_router(workflow_router)
api_router.include_router(v2_router, prefix="/v2")

# Compatibility aliases for pre-v2 clients. The frozen v1 health route remains intact.
v1_sprint9_router = APIRouter()
v1_sprint9_router.include_router(upload_router)
v1_sprint9_router.include_router(workflow_router)
api_router.include_router(v1_sprint9_router, prefix="/v1", include_in_schema=False)
