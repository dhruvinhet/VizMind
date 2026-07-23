"""NVIDIA NIM implementation of the LLM provider contract."""

from typing import Any

import httpx

from app.config.settings import Settings
from app.providers.base import (
    LLMProvider,
    ProviderConfigurationError,
    ProviderName,
    ProviderRequestError,
)


class NVIDIAProvider(LLMProvider):
    """Call an OpenAI-compatible NVIDIA NIM chat endpoint."""

    def __init__(self, settings: Settings) -> None:
        """Create an uninitialized provider from application settings."""
        self._settings = settings
        self._initialized = False

    @property
    def name(self) -> ProviderName:
        """Return the provider registry name."""
        return ProviderName.NVIDIA

    async def initialize(self) -> None:
        """Validate credentials and enable request-scoped HTTP clients."""
        api_key = self._settings.nvidia_api_key
        if api_key is None or not api_key.get_secret_value().strip():
            raise ProviderConfigurationError(
                "VIZMIND_NVIDIA_API_KEY is required for the NVIDIA provider"
            )
        self._initialized = True

    async def generate_structured_response(self, prompt: str) -> str:
        """Request a JSON-only response from NVIDIA NIM."""
        try:
            async with self._create_client() as client:
                response = await client.post(
                    "/v1/chat/completions",
                    json={
                        "model": self._settings.nvidia_model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0,
                        "response_format": {"type": "json_object"},
                    },
                )
            response.raise_for_status()
            payload: Any = response.json()
            content = payload["choices"][0]["message"]["content"]
        except (
            httpx.HTTPError,
            KeyError,
            IndexError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise ProviderRequestError(
                "NVIDIA NIM request failed or returned an invalid response"
            ) from error
        if not isinstance(content, str):
            raise ProviderRequestError("NVIDIA NIM returned non-text content")
        return content

    async def health_check(self) -> bool:
        """Check whether the configured NVIDIA models endpoint is reachable."""
        try:
            async with self._create_client() as client:
                response = await client.get("/v1/models")
            return response.is_success
        except (httpx.HTTPError, ProviderConfigurationError, RuntimeError):
            return False

    async def close(self) -> None:
        """Mark the provider unavailable for further requests."""
        self._initialized = False

    def _create_client(self) -> httpx.AsyncClient:
        if not self._initialized:
            raise ProviderConfigurationError("NVIDIA provider is not initialized")
        api_key = self._settings.nvidia_api_key
        if api_key is None or not api_key.get_secret_value().strip():
            raise ProviderConfigurationError(
                "VIZMIND_NVIDIA_API_KEY is required for the NVIDIA provider"
            )
        return httpx.AsyncClient(
            base_url=self._settings.nvidia_base_url,
            timeout=self._settings.llm_request_timeout_seconds,
            headers={"Authorization": f"Bearer {api_key.get_secret_value()}"},
        )
