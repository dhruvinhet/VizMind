"""Application dependency container definitions."""

import logging
from dataclasses import dataclass

from app.config.settings import Settings
from app.connectors import ConnectorFactory, ConnectorRegistry, create_default_registry
from app.plugins.registry import PluginRegistry
from app.plugins.validation import PluginValidator
from app.providers.base import LLMProvider
from app.providers.registry import ProviderRegistry, build_provider_registry
from app.services.intent_parser import IntentTensorParser
from app.services.semantic_understanding import SemanticUnderstandingService


@dataclass(frozen=True, slots=True)
class ApplicationContainer:
    """Hold initialized application-wide dependencies."""

    settings: Settings
    logger: logging.Logger
    provider_registry: ProviderRegistry
    llm_provider: LLMProvider
    semantic_service: SemanticUnderstandingService
    connector_registry: ConnectorRegistry
    connector_factory: ConnectorFactory
    plugin_registry: PluginRegistry

    @classmethod
    def build(cls, settings: Settings) -> "ApplicationContainer":
        """Initialize the configured provider and semantic service graph."""
        logger = logging.getLogger("vizmind")
        provider_registry = build_provider_registry()
        llm_provider = provider_registry.create(settings.llm_provider, settings)
        semantic_service = SemanticUnderstandingService(
            provider=llm_provider,
            parser=IntentTensorParser(),
            logger=logging.getLogger("vizmind.semantic"),
        )
        connector_registry = create_default_registry()
        return cls(
            settings=settings,
            logger=logger,
            provider_registry=provider_registry,
            llm_provider=llm_provider,
            semantic_service=semantic_service,
            connector_registry=connector_registry,
            connector_factory=ConnectorFactory(connector_registry),
            plugin_registry=PluginRegistry(PluginValidator(settings.version)),
        )
