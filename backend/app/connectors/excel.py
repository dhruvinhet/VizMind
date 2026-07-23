"""Excel connector wrapper over the frozen deterministic file analyzer."""

from app.connectors.file import FileConnector
from app.connectors.models import ConnectorMetadata, ExcelConnection
from app.data.dataset import Dataset


class ExcelConnector(FileConnector[ExcelConnection]):
    expected_suffixes = (".xlsx",)

    def load(self) -> Dataset:
        return self._analyze(sheet=self.configuration.sheet_name)

    def metadata(self) -> ConnectorMetadata:
        metadata = super().metadata()
        selected_sheet = (
            self._last_dataset.metadata.sheet_name
            if self._last_dataset is not None
            else self.configuration.sheet_name
        )
        return metadata.model_copy(
            update={"details": {**metadata.details, "sheet_name": selected_sheet}}
        )
