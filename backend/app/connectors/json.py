"""JSON connector wrapper over the frozen deterministic file analyzer."""

from app.connectors.file import FileConnector
from app.connectors.models import ConnectorMetadata, JSONConnection
from app.data.dataset import Dataset


class JSONConnector(FileConnector[JSONConnection]):
    expected_suffixes = (".json",)

    def load(self) -> Dataset:
        return self._analyze(encoding=self.configuration.encoding)

    def metadata(self) -> ConnectorMetadata:
        metadata = super().metadata()
        return metadata.model_copy(
            update={
                "details": {**metadata.details, "encoding": self.configuration.encoding}
            }
        )
