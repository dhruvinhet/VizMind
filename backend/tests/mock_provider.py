"""Reusable mocked LLM provider for semantic tests."""

from app.providers.base import LLMProvider, ProviderName


class MockProvider(LLMProvider):
    """Return a predefined response without making network calls."""

    def __init__(
        self,
        response: str,
        name: ProviderName = ProviderName.OLLAMA,
    ) -> None:
        """Initialize the mock with a response and provider identity."""
        self.response = response
        self.provider_name = name
        self.last_prompt: str | None = None
        self.call_count = 0

    @property
    def name(self) -> ProviderName:
        """Return the configured mock provider name."""
        return self.provider_name

    async def initialize(self) -> None:
        """Perform no initialization."""

    async def generate_structured_response(self, prompt: str) -> str:
        """Record the prompt and return the predefined response."""
        self.last_prompt = prompt
        self.call_count += 1
        return self.response

    async def health_check(self) -> bool:
        """Report the mock provider as healthy."""
        return True

    async def close(self) -> None:
        """Release no resources."""
