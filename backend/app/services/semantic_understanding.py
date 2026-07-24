"""Semantic understanding orchestration service."""

import logging
from time import perf_counter

from app.models.intent import IntentTensor
from app.providers.base import LLMProvider, LLMProviderError
from app.services.exceptions import IntentParsingError
from app.services.intent_parser import IntentTensorParser
from app.services.prompts import build_semantic_prompt


class SemanticUnderstandingService:
    """Convert natural-language queries into validated IntentTensor objects."""

    def __init__(
        self,
        provider: LLMProvider,
        parser: IntentTensorParser,
        logger: logging.Logger,
    ) -> None:
        """Initialize the service with its configured provider and parser."""
        self._provider = provider
        self._parser = parser
        self._logger = logger

    async def parse(
        self,
        query: str,
        *,
        allowed_fields: tuple[str, ...] | None = None,
    ) -> IntentTensor:
        """Build a prompt, invoke the provider, and validate its response."""
        started_at = perf_counter()
        provider_name = self._provider.name.value
        self._logger.info("Semantic parse started provider=%s", provider_name)

        try:
            prompt = build_semantic_prompt(query, allowed_fields)
            raw_response = await self._provider.generate_structured_response(prompt)
            intent = self._parser.parse(raw_response, original_query=query)
        except IntentParsingError as error:
            duration_ms = (perf_counter() - started_at) * 1000
            self._logger.warning(
                "Semantic parse validation failed provider=%s "
                "duration_ms=%.2f error=%s",
                provider_name,
                duration_ms,
                error,
            )
            raise
        except LLMProviderError as error:
            duration_ms = (perf_counter() - started_at) * 1000
            self._logger.error(
                "Semantic provider request failed provider=%s "
                "duration_ms=%.2f error=%s",
                provider_name,
                duration_ms,
                error,
            )
            raise

        duration_ms = (perf_counter() - started_at) * 1000
        self._logger.info(
            "Semantic parse succeeded provider=%s duration_ms=%.2f",
            provider_name,
            duration_ms,
        )
        return intent
