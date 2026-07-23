"""Extensible connector registration without global mutation."""

from collections.abc import Iterator
from typing import Any

from app.connectors.base import DataConnector
from app.connectors.exceptions import ConfigurationError, UnsupportedSource
from app.connectors.models import SourceType

type ConnectorClass = type[DataConnector[Any]]


class ConnectorRegistry:
    """Instance-scoped mapping from source types to connector implementations."""

    def __init__(self) -> None:
        self._connectors: dict[SourceType, ConnectorClass] = {}

    def register(self, source_type: SourceType, connector: ConnectorClass) -> None:
        if source_type in self._connectors:
            raise ConfigurationError(
                f"Connector '{source_type.value}' is already registered",
                source_type=source_type,
            )
        self._connectors[source_type] = connector

    def resolve(self, source_type: SourceType) -> ConnectorClass:
        try:
            return self._connectors[source_type]
        except KeyError as error:
            raise UnsupportedSource(
                f"No connector is registered for '{source_type.value}'",
                source_type=source_type,
            ) from error

    def supported_sources(self) -> tuple[SourceType, ...]:
        return tuple(sorted(self._connectors, key=lambda item: item.value))

    def __iter__(self) -> Iterator[tuple[SourceType, ConnectorClass]]:
        return iter(self._connectors.items())
