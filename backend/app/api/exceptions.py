"""Structured REST transport exceptions and FastAPI handlers."""

from typing import cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.responses import (
    ApiError,
    ResponseMetadata,
    error_response,
)


class ApiTransportError(Exception):
    """Expected transport failure with a safe HTTP representation."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        field: str | None = None,
        workflow_id: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.error = ApiError(code=code, message=message, field=field)
        self.workflow_id = workflow_id
        super().__init__(message)


class BadRequestError(ApiTransportError):
    """Expected malformed or unsupported client input."""

    def __init__(self, code: str, message: str, *, field: str | None = None) -> None:
        super().__init__(400, code, message, field=field)


class ResourceNotFoundError(ApiTransportError):
    """Expected missing transient API resource."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(404, code, message)


class PayloadTooLargeError(ApiTransportError):
    """Request body exceeds a configured resource budget."""

    def __init__(self, code: str, message: str, *, field: str | None = None) -> None:
        super().__init__(413, code, message, field=field)


class UnsupportedMediaTypeError(ApiTransportError):
    """Uploaded content does not match a supported media type or signature."""

    def __init__(self, code: str, message: str, *, field: str | None = None) -> None:
        super().__init__(415, code, message, field=field)


class TooManyRequestsError(ApiTransportError):
    """Expensive work was rejected by bounded admission control."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(429, code, message)


class WorkflowExecutionApiError(ApiTransportError):
    """Safe representation of an unsuccessful workflow context."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int,
        workflow_id: str,
    ) -> None:
        super().__init__(
            status_code,
            code,
            message,
            workflow_id=workflow_id,
        )


def register_api_exception_handlers(application: FastAPI) -> None:
    """Register safe structured error translation for the REST API."""

    @application.exception_handler(ApiTransportError)
    async def api_transport_error_handler(
        request: Request,
        error: ApiTransportError,
    ) -> JSONResponse:
        return _json_error(
            request,
            error.status_code,
            (error.error,),
            workflow_id=error.workflow_id,
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        error: RequestValidationError,
    ) -> JSONResponse:
        errors = tuple(
            ApiError(
                code="request_validation_error",
                message=str(detail["msg"]),
                field=".".join(str(item) for item in detail["loc"]),
            )
            for detail in error.errors()
        )
        return _json_error(request, 422, errors)

    @application.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        request: Request,
        error: StarletteHTTPException,
    ) -> JSONResponse:
        if request.url.path.startswith("/api/v1/semantic"):
            return JSONResponse(
                status_code=error.status_code,
                content={"detail": error.detail},
                headers=error.headers,
            )
        code = "route_not_found" if error.status_code == 404 else "http_error"
        message = (
            "Requested resource was not found"
            if error.status_code == 404
            else str(error.detail)
        )
        return _json_error(
            request,
            error.status_code,
            (ApiError(code=code, message=message),),
        )


def _json_error(
    request: Request,
    status_code: int,
    errors: tuple[ApiError, ...],
    *,
    workflow_id: str | None = None,
) -> JSONResponse:
    response = error_response(
        errors,
        ResponseMetadata(
            request_id=_request_id(request),
            framework_version=_framework_version(request),
            workflow_id=workflow_id,
        ),
    )
    return JSONResponse(
        status_code=status_code,
        content=response.model_dump(mode="json"),
    )


def _request_id(request: Request) -> str:
    return cast(str, getattr(request.state, "request_id", "unavailable"))


def _framework_version(request: Request) -> str:
    container = getattr(request.app.state, "container", None)
    if container is None:
        return "unknown"
    return cast(str, container.settings.version)
