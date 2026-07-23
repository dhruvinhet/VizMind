"""LLM provider interface and provider-specific exceptions."""

from abc import ABC, abstractmethod
from enum import StrEnum

from app.services.exceptions import SemanticUnderstandingError


class ProviderName(StrEnum):
    """Supported built-in LLM providers."""

    NVIDIA = "nvidia"
    OLLAMA = "ollama"


class LLMProviderError(SemanticUnderstandingError):
    """Base error raised by an LLM provider."""


class ProviderConfigurationError(LLMProviderError):
    """Raised when a provider lacks required configuration."""


class ProviderRequestError(LLMProviderError):
    """Raised when a provider request fails or returns an invalid envelope."""


class LLMProvider(ABC):
    """Contract implemented by every semantic LLM provider."""

    @property
    @abstractmethod
    def name(self) -> ProviderName:
        """Return the provider's stable registry name."""

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize provider resources and validate required configuration."""

    @abstractmethod
    async def generate_structured_response(self, prompt: str) -> str:
        """Generate a raw structured response for internal parsing."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Return whether the configured provider is reachable."""

    @abstractmethod
    async def close(self) -> None:
        """Release resources owned by the provider."""
