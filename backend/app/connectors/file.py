"""Shared lifecycle for frozen Sprint 7 file-loader wrappers."""

import hashlib
from pathlib import Path

from app.connectors.base import DataConnector
from app.connectors.exceptions import ConfigurationError, LoadFailure
from app.connectors.models import ConnectionConfiguration, ConnectorMetadata
from app.data.analyzer import DatasetAnalyzer
from app.data.dataset import Dataset
from app.data.exceptions import DataIntelligenceError


class FileConnector[ConfigurationT: ConnectionConfiguration](
    DataConnector[ConfigurationT]
):
    """Base for connectors that delegate unchanged to DatasetAnalyzer."""

    expected_suffixes: tuple[str, ...] = ()

    def __init__(self, configuration: ConfigurationT) -> None:
        super().__init__(configuration)
        self._last_dataset: Dataset | None = None

    @property
    def path(self) -> Path:
        value = getattr(self.configuration, "path", None)
        if not isinstance(value, Path):
            raise ConfigurationError(
                "File connector requires a path",
                source_type=self.configuration.source_type,
            )
        return value

    def validate(self) -> None:
        if not self.path.is_file():
            raise ConfigurationError(
                f"Source file '{self.path}' does not exist",
                source_type=self.configuration.source_type,
            )
        if self.path.suffix.lower() not in self.expected_suffixes:
            raise ConfigurationError(
                f"Expected one of {', '.join(self.expected_suffixes)}",
                source_type=self.configuration.source_type,
            )

    def connect(self) -> None:
        self.validate()
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    def metadata(self) -> ConnectorMetadata:
        details = {
            "path": str(self.path.resolve()),
            "file_size": self.path.stat().st_size if self.path.is_file() else 0,
            "checksum": hashlib.sha256(self.path.read_bytes()).hexdigest()
            if self.path.is_file()
            else None,
        }
        return ConnectorMetadata(
            source_type=self.configuration.source_type,
            connected=self._connected,
            details=details,
        )

    def _analyze(self, *, encoding: str = "utf-8", sheet: str | None = None) -> Dataset:
        self._require_connected()
        try:
            dataset = DatasetAnalyzer().analyze(
                self.path, encoding=encoding, sheet_name=sheet
            )
            self._last_dataset = dataset
            return dataset
        except DataIntelligenceError as error:
            raise LoadFailure(
                "File source could not be loaded",
                source_type=self.configuration.source_type,
                details=tuple(issue.code for issue in error.issues),
            ) from error
