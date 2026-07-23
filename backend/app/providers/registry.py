"""Registry and factory for configured LLM providers."""

from collections.abc import Callable

from app.config.settings import Settings
from app.providers.base import LLMProvider, ProviderName
from app.providers.nvidia import NVIDIAProvider
from app.providers.ollama import OllamaProvider

ProviderFactory = Callable[[Settings], LLMProvider]


class ProviderRegistryError(ValueError):
    """Raised for invalid provider registry operations."""


class ProviderRegistry:
    """Map provider names to factories without coupling consumers to classes."""

    def __init__(self) -> None:
        """Initialize an empty provider registry."""
        self._factories: dict[ProviderName, ProviderFactory] = {}

    def register(
        self,
        name: ProviderName,
        factory: ProviderFactory,
        *,
        replace: bool = False,
    ) -> None:
        """Register a provider factory under a stable name."""
        if name in self._factories and not replace:
            message = f"Provider '{name.value}' is already registered"
            raise ProviderRegistryError(message)
        self._factories[name] = factory

    def create(self, name: ProviderName, settings: Settings) -> LLMProvider:
        """Construct the configured provider or fail with a meaningful error."""
        try:
            factory = self._factories[name]
        except KeyError as error:
            raise ProviderRegistryError(
                f"Provider '{name.value}' is not registered"
            ) from error
        return factory(settings)

    @property
    def registered_names(self) -> frozenset[ProviderName]:
        """Return the immutable set of registered provider names."""
        return frozenset(self._factories)


def build_provider_registry() -> ProviderRegistry:
    """Build the default registry containing all built-in providers."""
    registry = ProviderRegistry()
    registry.register(ProviderName.NVIDIA, NVIDIAProvider)
    registry.register(ProviderName.OLLAMA, OllamaProvider)
    return registry
