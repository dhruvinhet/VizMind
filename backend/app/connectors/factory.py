"""Configuration-driven connector construction."""

from typing import cast

from app.connectors.base import DataConnector
from app.connectors.models import ConnectorConfiguration
from app.connectors.registry import ConnectorRegistry


class ConnectorFactory:
    """Create configured connectors resolved only through a registry."""

    def __init__(self, registry: ConnectorRegistry) -> None:
        self._registry = registry

    def create(
        self, configuration: ConnectorConfiguration
    ) -> DataConnector[ConnectorConfiguration]:
        connector_class = self._registry.resolve(configuration.source_type)
        return cast(
            DataConnector[ConnectorConfiguration], connector_class(configuration)
        )
