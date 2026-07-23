"""Public orchestration for the deterministic data intelligence pipeline."""

import hashlib
from pathlib import Path

from app.data.dataset import Dataset
from app.data.inference import SchemaInferer
from app.data.loader import DatasetLoader
from app.data.metadata import DatasetMetadata
from app.data.profile import ProfileBuilder
from app.data.relationships import RelationshipDiscoverer, RelationshipGraph


class DatasetAnalyzer:
    """Load, infer, profile, relate, and return a canonical Dataset."""

    def __init__(
        self,
        loader: DatasetLoader | None = None,
        inferer: SchemaInferer | None = None,
        profile_builder: ProfileBuilder | None = None,
        relationship_discoverer: RelationshipDiscoverer | None = None,
    ) -> None:
        self._loader = loader or DatasetLoader()
        self._inferer = inferer or SchemaInferer()
        self._profile_builder = profile_builder or ProfileBuilder()
        self._relationship_discoverer = (
            relationship_discoverer or RelationshipDiscoverer()
        )

    def analyze(
        self,
        source: str | Path,
        *,
        encoding: str = "utf-8",
        sheet_name: str | None = None,
    ) -> Dataset:
        """Execute the complete deterministic analysis pipeline."""
        loaded = self._loader.load(
            source,
            encoding=encoding,
            sheet_name=sheet_name,
        )
        inference = self._inferer.infer(loaded.table)
        profile = self._profile_builder.build(loaded.table, inference)
        dataset_id = _dataset_id(loaded.checksum, loaded.sheet_name)
        relationships = self._relationship_discoverer.discover(
            dataset_id,
            loaded.table,
            inference.schema,
        )
        metadata = DatasetMetadata(
            created_at=loaded.modified_at,
            loader=loaded.loader,
            format=loaded.format,
            checksum=loaded.checksum,
            file_size=loaded.file_size,
            encoding=loaded.encoding,
            sheet_name=loaded.sheet_name,
        )
        return Dataset(
            dataset_id=dataset_id,
            name=loaded.name,
            source_type=loaded.source_type,
            row_count=loaded.table.row_count,
            column_count=loaded.table.column_count,
            columns=inference.schema.columns,
            schema=inference.schema,
            profile=profile,
            relationships=relationships,
            metadata=metadata,
            raw_dataframe=loaded.table,
        )

    def compare_relationships(
        self,
        left: Dataset,
        right: Dataset,
    ) -> RelationshipGraph:
        """Discover cross-dataset relationships without joining either dataset."""
        return self._relationship_discoverer.compare(
            left.dataset_id,
            left.raw_dataframe,
            left.dataset_schema,
            right.dataset_id,
            right.raw_dataframe,
            right.dataset_schema,
        )


def _dataset_id(checksum: str, sheet_name: str | None) -> str:
    material = f"{checksum}:{sheet_name or ''}:1.0".encode()
    return f"ds_{hashlib.sha256(material).hexdigest()[:24]}"
