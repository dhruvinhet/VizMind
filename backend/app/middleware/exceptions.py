"""Unhandled exception logging and response middleware."""

import logging
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

RequestHandler = Callable[[Request], Awaitable[Response]]


class UnhandledExceptionMiddleware(BaseHTTPMiddleware):
    """Convert unexpected exceptions into safe JSON responses."""

    def __init__(self, app: ASGIApp) -> None:
        """Initialize middleware with its application logger."""
        super().__init__(app)
        self._logger = logging.getLogger("vizmind.errors")

    async def dispatch(
        self,
        request: Request,
        call_next: RequestHandler,
    ) -> Response:
        """Log unexpected exceptions without leaking internal details."""
        try:
            return await call_next(request)
        except Exception:
            self._logger.exception(
                "Unhandled exception while processing %s %s",
                request.method,
                request.url.path,
            )
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error"},
            )
