"""FastAPI application construction and lifecycle management."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.dependencies import ApiDependencies
from app.api.exceptions import register_api_exception_handlers
from app.api.middleware import ApiTransportMiddleware
from app.api.router import api_router
from app.config.settings import Settings, load_settings
from app.core.logging import configure_logging
from app.dependencies.container import ApplicationContainer


def create_application(settings: Settings | None = None) -> FastAPI:
    """Create and configure a VizMind FastAPI application instance."""
    resolved_settings = settings or load_settings()
    configure_logging(resolved_settings.log_level)
    container = ApplicationContainer.build(resolved_settings)
    api_dependencies = ApiDependencies.build(container)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logger = container.logger
        app.state.container = container
        logger.info(
            "Starting %s version %s in %s mode",
            resolved_settings.service_name,
            resolved_settings.version,
            resolved_settings.environment.value,
        )
        await container.llm_provider.initialize()
        try:
            yield
        finally:
            api_dependencies.close()
            await container.llm_provider.close()
            logger.info("Stopping %s", resolved_settings.service_name)

    application = FastAPI(
        title=resolved_settings.service_name,
        version=resolved_settings.version,
        lifespan=lifespan,
        docs_url=(
            None if resolved_settings.environment.value == "production" else "/docs"
        ),
        redoc_url=(
            None if resolved_settings.environment.value == "production" else "/redoc"
        ),
        openapi_url=(
            None
            if resolved_settings.environment.value == "production"
            else "/openapi.json"
        ),
    )
    application.state.container = container
    application.state.api_dependencies = api_dependencies
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    application.add_middleware(ApiTransportMiddleware)
    register_api_exception_handlers(application)
    application.include_router(api_router)
    return application
