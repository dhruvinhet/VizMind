"""Temporary dataset upload transport endpoint."""

from typing import Annotated, cast

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from pydantic import ValidationError

from app.api.dependencies import ApiDependencies, get_api_dependencies
from app.api.exceptions import BadRequestError
from app.api.responses import (
    ApiResponse,
    ResponseMetadata,
    UploadData,
    success_response,
)
from app.api.schemas import UploadRequest

router = APIRouter(tags=["uploads"])


@router.post(
    "/upload",
    response_model=ApiResponse[UploadData],
    status_code=status.HTTP_201_CREATED,
)
async def upload_dataset(
    request: Request,
    file: Annotated[UploadFile, File(...)],
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[UploadData]:
    """Validate and temporarily store a complete CSV, XLSX, or JSON upload."""
    try:
        upload_request = UploadRequest(
            filename=file.filename or "",
            content_type=file.content_type,
        )
    except ValidationError as error:
        raise BadRequestError(
            "invalid_upload_metadata",
            "Uploaded file metadata is invalid",
            field="file",
        ) from error
    dependencies.cleanup()
    asset = await dependencies.uploads.save_upload(upload_request, file)
    return success_response(
        UploadData(
            upload_id=asset.upload_id,
            filename=asset.filename,
            format=asset.format,
            size_bytes=asset.size_bytes,
            checksum=asset.checksum,
        ),
        ResponseMetadata(
            request_id=cast(str, request.state.request_id),
            framework_version=dependencies.framework_version,
        ),
    )
