"""API version 1 route registration."""

from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.semantic import router as semantic_router

router = APIRouter()
router.include_router(health_router)
router.include_router(semantic_router)
