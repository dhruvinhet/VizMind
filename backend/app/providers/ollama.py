"""Ollama implementation of the LLM provider contract."""

from typing import Any

import httpx

from app.config.settings import Settings
from app.providers.base import (
    LLMProvider,
    ProviderConfigurationError,
    ProviderName,
    ProviderRequestError,
)


class OllamaProvider(LLMProvider):
    """Call a locally or remotely hosted Ollama chat API."""

    def __init__(self, settings: Settings) -> None:
        """Create an uninitialized provider from application settings."""
        self._settings = settings
        self._initialized = False

    @property
    def name(self) -> ProviderName:
        """Return the provider registry name."""
        return ProviderName.OLLAMA

    async def initialize(self) -> None:
        """Mark the provider ready to create request-scoped HTTP clients."""
        self._initialized = True

    async def generate_structured_response(self, prompt: str) -> str:
        """Request a JSON response from Ollama."""
        try:
            async with self._create_client() as client:
                response = await client.post(
                    "/api/chat",
                    json={
                        "model": self._settings.ollama_model,
                        "messages": [{"role": "user", "content": prompt}],
                        "format": "json",
                        "stream": False,
                        "options": {"temperature": 0},
                    },
                )
            response.raise_for_status()
            payload: Any = response.json()
            content = payload["message"]["content"]
        except (
            httpx.HTTPError,
            KeyError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise ProviderRequestError(
                "Ollama request failed or returned an invalid response"
            ) from error
        if not isinstance(content, str):
            raise ProviderRequestError("Ollama returned non-text content")
        return content

    async def health_check(self) -> bool:
        """Check whether the configured Ollama instance is reachable."""
        try:
            async with self._create_client() as client:
                response = await client.get("/api/tags")
            return response.is_success
        except (httpx.HTTPError, ProviderConfigurationError, RuntimeError):
            return False

    async def close(self) -> None:
        """Mark the provider unavailable for further requests."""
        self._initialized = False

    def _create_client(self) -> httpx.AsyncClient:
        if not self._initialized:
            raise ProviderConfigurationError("Ollama provider is not initialized")
        return httpx.AsyncClient(
            base_url=self._settings.ollama_base_url,
            timeout=self._settings.llm_request_timeout_seconds,
        )
