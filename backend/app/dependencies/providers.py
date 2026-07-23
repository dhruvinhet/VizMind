"""FastAPI dependency providers."""

import logging

from fastapi import Request

from app.config.settings import Settings
from app.dependencies.container import ApplicationContainer
from app.services.semantic_understanding import SemanticUnderstandingService


def get_container(request: Request) -> ApplicationContainer:
    """Return the application dependency container."""
    container: ApplicationContainer = request.app.state.container
    return container


def get_settings(request: Request) -> Settings:
    """Return validated application settings."""
    return get_container(request).settings


def get_logger(request: Request) -> logging.Logger:
    """Return the application logger."""
    return get_container(request).logger


def get_semantic_service(request: Request) -> SemanticUnderstandingService:
    """Return the configured semantic understanding service."""
    return get_container(request).semantic_service
