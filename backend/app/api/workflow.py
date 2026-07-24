"""Workflow execution and artifact retrieval transport endpoints."""

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Path, Request

from app.api.dependencies import ApiDependencies, get_api_dependencies
from app.api.exceptions import ResourceNotFoundError, WorkflowExecutionApiError
from app.api.responses import (
    ApiResponse,
    ArtifactData,
    ResponseMetadata,
    WorkflowData,
    success_response,
)
from app.api.schemas import QueryRequest, WorkflowRequest
from app.api.serializers import (
    serialize_explanation,
    serialize_renderer_output,
    serialize_validation_report,
    serialize_workflow_context,
)
from app.orchestrator.context import WorkflowContext
from app.orchestrator.models import StageName, WorkflowStatus
from app.rendering.adapter import RendererName

router = APIRouter(tags=["workflow"])
WorkflowIdentifier = Annotated[str, Path(pattern=r"^wf_[a-f0-9]{24}$")]


@router.post("/workflow", response_model=ApiResponse[WorkflowData])
def execute_workflow(
    payload: WorkflowRequest,
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[WorkflowData]:
    """Execute and retain one complete workflow for a temporary upload."""
    return _execute(
        payload.upload_id,
        payload.user_query,
        payload.renderer.renderer,
        payload.encoding,
        payload.sheet_name,
        request,
        dependencies,
    )


@router.post("/query", response_model=ApiResponse[WorkflowData])
def execute_query(
    payload: QueryRequest,
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[WorkflowData]:
    """Execute the same workflow through the concise query request contract."""
    return _execute(
        payload.upload_id,
        payload.query,
        payload.renderer.renderer,
        payload.encoding,
        payload.sheet_name,
        request,
        dependencies,
    )


@router.get("/workflow/{workflow_id}", response_model=ApiResponse[WorkflowData])
def get_workflow(
    workflow_id: WorkflowIdentifier,
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[WorkflowData]:
    """Return a previously executed application-scoped workflow context."""
    context = dependencies.workflows.get(workflow_id)
    return success_response(
        WorkflowData(workflow=serialize_workflow_context(context)),
        _metadata(request, dependencies, workflow_id),
    )


@router.get(
    "/explanation/{workflow_id}",
    response_model=ApiResponse[ArtifactData],
)
def get_explanation(
    workflow_id: WorkflowIdentifier,
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[ArtifactData]:
    """Return the explanation artifact from one completed workflow."""
    context = dependencies.workflows.get(workflow_id)
    if context.explanation is None:
        raise _artifact_missing("explanation")
    return success_response(
        ArtifactData(
            workflow_id=workflow_id,
            artifact=serialize_explanation(context.explanation),
        ),
        _metadata(request, dependencies, workflow_id),
    )


@router.get(
    "/validation/{workflow_id}",
    response_model=ApiResponse[ArtifactData],
)
def get_validation(
    workflow_id: WorkflowIdentifier,
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[ArtifactData]:
    """Return the validation artifact from one completed workflow."""
    context = dependencies.workflows.get(workflow_id)
    if context.validation_report is None:
        raise _artifact_missing("validation")
    return success_response(
        ArtifactData(
            workflow_id=workflow_id,
            artifact=serialize_validation_report(context.validation_report),
        ),
        _metadata(request, dependencies, workflow_id),
    )


@router.get("/render/{workflow_id}", response_model=ApiResponse[ArtifactData])
def get_render(
    workflow_id: WorkflowIdentifier,
    request: Request,
    dependencies: Annotated[ApiDependencies, Depends(get_api_dependencies)],
) -> ApiResponse[ArtifactData]:
    """Return the renderer output artifact from one completed workflow."""
    context = dependencies.workflows.get(workflow_id)
    if context.renderer_output is None:
        raise _artifact_missing("render")
    return success_response(
        ArtifactData(
            workflow_id=workflow_id,
            artifact=serialize_renderer_output(context.renderer_output),
        ),
        _metadata(request, dependencies, workflow_id),
    )


def _execute(
    upload_id: str,
    user_query: str,
    renderer_name: RendererName,
    encoding: str,
    sheet_name: str | None,
    request: Request,
    dependencies: ApiDependencies,
) -> ApiResponse[WorkflowData]:
    dependencies.cleanup()
    asset = dependencies.uploads.get(upload_id)
    engine = dependencies.engine_for(renderer_name)
    with dependencies.workflow_admission.slot():
        context = engine.execute(
            asset.path,
            user_query,
            encoding=encoding,
            sheet_name=sheet_name,
        )
    dependencies.workflows.put(context)
    if context.status is WorkflowStatus.FAILED:
        _raise_workflow_failure(context)
    return success_response(
        WorkflowData(workflow=serialize_workflow_context(context)),
        _metadata(request, dependencies, context.workflow_id),
    )


def _raise_workflow_failure(context: WorkflowContext) -> None:
    if not context.errors:
        raise WorkflowExecutionApiError(
            "workflow_failed",
            "The workflow could not complete",
            status_code=500,
            workflow_id=context.workflow_id,
        )
    error = context.errors[0]
    status_code = _workflow_error_status(error.stage, error.exception_type)
    message = f"The {error.stage.value} stage could not complete"
    if error.exception_type == "FieldResolutionError" and error.details:
        message = "Unknown dataset field(s): " + ", ".join(error.details)
    raise WorkflowExecutionApiError(
        error.code,
        message,
        status_code=status_code,
        workflow_id=context.workflow_id,
    )


def _workflow_error_status(stage: StageName, exception_type: str) -> int:
    if stage in {StageName.DATASET, StageName.VALIDATION}:
        return 422
    if stage is StageName.SEMANTIC:
        if exception_type in {"FieldResolutionError", "IntentParsingError"}:
            return 422
        if exception_type == "ProviderConfigurationError":
            return 503
        return 502
    return 500


def _artifact_missing(name: str) -> ResourceNotFoundError:
    return ResourceNotFoundError(
        "artifact_not_available",
        f"The requested {name} artifact is not available",
    )


def _metadata(
    request: Request,
    dependencies: ApiDependencies,
    workflow_id: str,
) -> ResponseMetadata:
    return ResponseMetadata(
        request_id=cast(str, request.state.request_id),
        framework_version=dependencies.framework_version,
        workflow_id=workflow_id,
    )
