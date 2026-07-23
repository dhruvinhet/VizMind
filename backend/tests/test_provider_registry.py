"""LLM provider registry tests."""

import pytest

from app.config.settings import Settings
from app.providers.base import ProviderName
from app.providers.registry import ProviderRegistry, ProviderRegistryError
from tests.mock_provider import MockProvider


def test_registry_creates_provider_from_registered_factory() -> None:
    """A registered name resolves through its factory without conditionals."""
    registry = ProviderRegistry()
    expected = MockProvider("{}")
    registry.register(ProviderName.OLLAMA, lambda _: expected)

    provider = registry.create(ProviderName.OLLAMA, Settings())

    assert provider is expected
    assert registry.registered_names == frozenset({ProviderName.OLLAMA})


def test_registry_rejects_unregistered_provider() -> None:
    """Missing provider registrations fail with a meaningful registry error."""
    registry = ProviderRegistry()

    with pytest.raises(ProviderRegistryError, match="not registered"):
        registry.create(ProviderName.NVIDIA, Settings())
