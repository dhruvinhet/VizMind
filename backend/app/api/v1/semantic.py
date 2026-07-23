"""Semantic understanding API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies.providers import get_semantic_service
from app.models.intent import IntentTensor
from app.models.semantic import SemanticParseRequest
from app.providers.base import (
    LLMProviderError,
    ProviderConfigurationError,
)
from app.services.exceptions import IntentParsingError
from app.services.semantic_understanding import SemanticUnderstandingService

router = APIRouter(prefix="/semantic", tags=["semantic"])


@router.post("/parse", response_model=IntentTensor)
async def parse_semantic_query(
    request: SemanticParseRequest,
    service: Annotated[SemanticUnderstandingService, Depends(get_semantic_service)],
) -> IntentTensor:
    """Convert a visualization query into a validated IntentTensor."""
    try:
        return await service.parse(request.query)
    except IntentParsingError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Provider response could not be validated as an IntentTensor",
        ) from error
    except ProviderConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The configured semantic provider is unavailable",
        ) from error
    except LLMProviderError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The semantic provider request failed",
        ) from error
