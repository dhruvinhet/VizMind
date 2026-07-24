"""Request metadata, timing, logging, and safe exception middleware."""

import logging
import re
from collections.abc import Awaitable, Callable
from time import perf_counter
from typing import cast
from uuid import uuid4

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.api.responses import ApiError, ResponseMetadata, error_response

RequestHandler = Callable[[Request], Awaitable[Response]]
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class ApiTransportMiddleware(BaseHTTPMiddleware):
    """Attach request metadata and translate unexpected exceptions safely."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)
        self._logger = logging.getLogger("vizmind.api")

    async def dispatch(
        self,
        request: Request,
        call_next: RequestHandler,
    ) -> Response:
        """Track one request without exposing internal exception details."""
        request_id = _request_id(request)
        request.state.request_id = request_id
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            self._logger.exception(
                "Unhandled API exception request_id=%s method=%s path=%s",
                request_id,
                request.method,
                request.url.path,
            )
            envelope = error_response(
                (
                    ApiError(
                        code="internal_server_error",
                        message="Internal server error",
                    ),
                ),
                ResponseMetadata(
                    request_id=request_id,
                    framework_version=_framework_version(request),
                ),
            )
            response = JSONResponse(
                status_code=500,
                content=envelope.model_dump(mode="json"),
            )
        duration_ms = round(max(0.0, (perf_counter() - started) * 1000), 3)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Execution-Time-Ms"] = f"{duration_ms:.3f}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        self._logger.info(
            "API request completed request_id=%s method=%s path=%s status=%s "
            "duration_ms=%.3f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response


def _request_id(request: Request) -> str:
    supplied = request.headers.get("X-Request-ID", "")
    if REQUEST_ID_PATTERN.fullmatch(supplied):
        return supplied
    return f"req_{uuid4().hex}"


def _framework_version(request: Request) -> str:
    container = getattr(request.app.state, "container", None)
    if container is None:
        return "unknown"
    return cast(str, container.settings.version)
