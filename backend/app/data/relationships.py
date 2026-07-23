"""Deterministic relationship graph models and discovery."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.data.schema import PhysicalType, Schema, SemanticType
from app.data.types import ScalarValue, scalar_key

if TYPE_CHECKING:
    from app.data.dataset import ImmutableTable

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class RelationshipKind(StrEnum):
    """Supported deterministic relationship evidence types."""

    IDENTICAL_COLUMN_NAME = "identical_column_name"
    SHARED_IDENTIFIER = "shared_identifier"
    FOREIGN_KEY_CANDIDATE = "foreign_key_candidate"


class RelationshipNode(BaseModel):
    """A dataset column represented in the relationship graph."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dataset_id: NonEmptyString
    column: NonEmptyString
    physical_type: PhysicalType
    semantic_type: SemanticType


class JoinKeyCandidate(BaseModel):
    """A structurally suitable join-key column."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dataset_id: NonEmptyString
    column: NonEmptyString
    uniqueness_ratio: float = Field(ge=0.0, le=1.0)
    nullable: bool


class RelationshipEdge(BaseModel):
    """Evidence connecting two compatible dataset columns."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: RelationshipKind
    left_dataset_id: NonEmptyString
    left_column: NonEmptyString
    right_dataset_id: NonEmptyString
    right_column: NonEmptyString
    overlap_ratio: float = Field(ge=0.0, le=1.0)


class RelationshipGraph(BaseModel):
    """Immutable relationship findings without data joins or mutation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    nodes: tuple[RelationshipNode, ...] = Field(default_factory=tuple)
    candidate_join_keys: tuple[JoinKeyCandidate, ...] = Field(default_factory=tuple)
    identical_column_names: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    shared_identifiers: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    edges: tuple[RelationshipEdge, ...] = Field(default_factory=tuple)


class RelationshipDiscoverer:
    """Discover structural key relationships from immutable tables and schemas."""

    def discover(
        self,
        dataset_id: str,
        table: ImmutableTable,
        schema: Schema,
    ) -> RelationshipGraph:
        """Build a relationship graph for one dataset."""
        nodes = tuple(
            RelationshipNode(
                dataset_id=dataset_id,
                column=column.name,
                physical_type=column.physical_type,
                semantic_type=column.semantic_type,
            )
            for column in schema.columns
        )
        candidates = tuple(
            JoinKeyCandidate(
                dataset_id=dataset_id,
                column=column.name,
                uniqueness_ratio=(column.cardinality / table.row_count),
                nullable=column.nullable,
            )
            for column in schema.columns
            if column.name in schema.identifier_columns
        )
        edges = self._within_dataset_edges(dataset_id, table, schema)
        return RelationshipGraph(
            nodes=nodes,
            candidate_join_keys=candidates,
            edges=edges,
        )

    def compare(
        self,
        left_id: str,
        left_table: ImmutableTable,
        left_schema: Schema,
        right_id: str,
        right_table: ImmutableTable,
        right_schema: Schema,
    ) -> RelationshipGraph:
        """Compare two datasets for identical, shared, and foreign-key evidence."""
        left_columns = {column.name: column for column in left_schema.columns}
        right_columns = {column.name: column for column in right_schema.columns}
        identical = tuple(sorted(set(left_columns) & set(right_columns)))
        shared = tuple(
            name
            for name in identical
            if name in left_schema.identifier_columns
            and name in right_schema.identifier_columns
        )
        edges: list[RelationshipEdge] = []
        for left_column in left_schema.columns:
            for right_column in right_schema.columns:
                if not _compatible_types(
                    left_column.physical_type,
                    right_column.physical_type,
                ):
                    continue
                overlap = _overlap_ratio(
                    left_table.column_values(left_column.name),
                    right_table.column_values(right_column.name),
                )
                if left_column.name == right_column.name:
                    edges.append(
                        RelationshipEdge(
                            kind=RelationshipKind.IDENTICAL_COLUMN_NAME,
                            left_dataset_id=left_id,
                            left_column=left_column.name,
                            right_dataset_id=right_id,
                            right_column=right_column.name,
                            overlap_ratio=overlap,
                        )
                    )
                if (
                    left_column.semantic_type is SemanticType.IDENTIFIER
                    and right_column.semantic_type is SemanticType.IDENTIFIER
                    and overlap > 0.0
                ):
                    edges.append(
                        RelationshipEdge(
                            kind=RelationshipKind.SHARED_IDENTIFIER,
                            left_dataset_id=left_id,
                            left_column=left_column.name,
                            right_dataset_id=right_id,
                            right_column=right_column.name,
                            overlap_ratio=overlap,
                        )
                    )
                if (
                    left_column.unique != right_column.unique
                    and left_column.cardinality > 0
                    and right_column.cardinality > 0
                ):
                    foreign_overlap = (
                        _overlap_ratio(
                            right_table.column_values(right_column.name),
                            left_table.column_values(left_column.name),
                        )
                        if left_column.unique
                        else _overlap_ratio(
                            left_table.column_values(left_column.name),
                            right_table.column_values(right_column.name),
                        )
                    )
                    if foreign_overlap < 0.8:
                        continue
                    edges.append(
                        RelationshipEdge(
                            kind=RelationshipKind.FOREIGN_KEY_CANDIDATE,
                            left_dataset_id=left_id,
                            left_column=left_column.name,
                            right_dataset_id=right_id,
                            right_column=right_column.name,
                            overlap_ratio=foreign_overlap,
                        )
                    )
        nodes = (
            self.discover(left_id, left_table, left_schema).nodes
            + self.discover(right_id, right_table, right_schema).nodes
        )
        candidates = (
            self.discover(left_id, left_table, left_schema).candidate_join_keys
            + self.discover(right_id, right_table, right_schema).candidate_join_keys
        )
        return RelationshipGraph(
            nodes=nodes,
            candidate_join_keys=candidates,
            identical_column_names=identical,
            shared_identifiers=shared,
            edges=tuple(
                sorted(
                    edges,
                    key=lambda edge: (
                        edge.kind.value,
                        edge.left_column,
                        edge.right_column,
                    ),
                )
            ),
        )

    @staticmethod
    def _within_dataset_edges(
        dataset_id: str,
        table: ImmutableTable,
        schema: Schema,
    ) -> tuple[RelationshipEdge, ...]:
        edges: list[RelationshipEdge] = []
        unique_columns = tuple(column for column in schema.columns if column.unique)
        non_unique_columns = tuple(
            column for column in schema.columns if not column.unique
        )
        for primary in unique_columns:
            for foreign in non_unique_columns:
                if not _compatible_types(
                    primary.physical_type,
                    foreign.physical_type,
                ):
                    continue
                overlap = _overlap_ratio(
                    table.column_values(foreign.name),
                    table.column_values(primary.name),
                )
                if overlap >= 0.8:
                    edges.append(
                        RelationshipEdge(
                            kind=RelationshipKind.FOREIGN_KEY_CANDIDATE,
                            left_dataset_id=dataset_id,
                            left_column=foreign.name,
                            right_dataset_id=dataset_id,
                            right_column=primary.name,
                            overlap_ratio=overlap,
                        )
                    )
        return tuple(
            sorted(edges, key=lambda edge: (edge.left_column, edge.right_column))
        )


def _compatible_types(left: PhysicalType, right: PhysicalType) -> bool:
    if left is right:
        return True
    return {left, right} <= {PhysicalType.INTEGER, PhysicalType.FLOAT}


def _overlap_ratio(
    candidate_values: tuple[ScalarValue, ...],
    reference_values: tuple[ScalarValue, ...],
) -> float:
    candidate = {scalar_key(value) for value in candidate_values if value is not None}
    reference = {scalar_key(value) for value in reference_values if value is not None}
    if not candidate:
        return 0.0
    return len(candidate & reference) / len(candidate)
