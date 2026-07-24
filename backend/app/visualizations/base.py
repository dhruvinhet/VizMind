"""Visualization plugin contract and reusable declarative implementation."""

from abc import ABC, abstractmethod
from math import isfinite

from app.data.dataset import Dataset
from app.data.schema import SemanticType
from app.models.intent import IntentTensor
from app.visualizations.detection import detect_dataset_capabilities
from app.visualizations.models import (
    RendererConfiguration,
    VisualizationMetadata,
    VisualizationScore,
    VisualizationValidation,
)


class VisualizationPlugin(ABC):
    @property
    @abstractmethod
    def metadata(self) -> VisualizationMetadata: ...

    @abstractmethod
    def supports(self, dataset: Dataset | None, intent: IntentTensor) -> bool: ...

    @abstractmethod
    def calculate_score(
        self, dataset: Dataset | None, intent: IntentTensor
    ) -> VisualizationScore: ...

    @abstractmethod
    def validate(
        self, dataset: Dataset | None, intent: IntentTensor
    ) -> VisualizationValidation: ...

    @abstractmethod
    def render(self) -> RendererConfiguration: ...

    @abstractmethod
    def generate_explanation(self, score: VisualizationScore) -> str: ...

    @abstractmethod
    def generate_alternatives(self) -> tuple[str, ...]: ...

    @abstractmethod
    def estimate_confidence(self, score: float) -> float: ...


class DeclarativeVisualizationPlugin(VisualizationPlugin):
    """Data-driven plugin with deterministic compatibility and scoring."""

    def __init__(
        self,
        metadata: VisualizationMetadata,
        *,
        alternatives: tuple[str, ...] = (),
    ) -> None:
        self._metadata = metadata
        self._alternatives = alternatives

    @property
    def metadata(self) -> VisualizationMetadata:
        return self._metadata

    def supports(self, dataset: Dataset | None, intent: IntentTensor) -> bool:
        return self.validate(dataset, intent).valid

    def validate(
        self, dataset: Dataset | None, intent: IntentTensor
    ) -> VisualizationValidation:
        requirements = self.metadata.field_requirements
        issues: list[str] = []
        if len(intent.dimensions) < requirements.required_dimensions:
            issues.append(f"requires {requirements.required_dimensions} dimension(s)")
        if len(intent.measures) < requirements.required_measures:
            issues.append(f"requires {requirements.required_measures} measure(s)")
        if dataset is not None:
            if dataset.row_count < self.metadata.minimum_dataset_size:
                issues.append(
                    f"requires at least {self.metadata.minimum_dataset_size} rows"
                )
            columns = {column.name: column for column in dataset.schema.columns}
            referenced_fields = (*intent.dimensions, *intent.measures)
            missing = sorted(
                field for field in referenced_fields if field not in columns
            )
            if missing:
                issues.append("unknown fields: " + ", ".join(missing))
            if self.metadata.maximum_recommended_categories is not None:
                for field in intent.dimensions:
                    column = columns.get(field)
                    if (
                        column is not None
                        and column.semantic_type
                        in {SemanticType.CATEGORICAL, SemanticType.IDENTIFIER}
                        and column.cardinality
                        > self.metadata.maximum_recommended_categories
                    ):
                        issues.append(
                            f"{field} has {column.cardinality} categories; recommended "
                            f"maximum is {self.metadata.maximum_recommended_categories}"
                        )
            detected = detect_dataset_capabilities(dataset)
            referenced_set = set((*intent.dimensions, *intent.measures))
            if "temporal" in self.metadata.capabilities and not (
                referenced_set & set(detected.temporal_fields)
            ):
                issues.append("requires a detected temporal field")
            if "geographic" in self.metadata.capabilities and not _has_geography(
                dataset, referenced_set
            ):
                issues.append("requires numeric latitude and longitude fields")
            if (
                "hierarchical" in self.metadata.capabilities
                and len(intent.dimensions) < 2
            ):
                issues.append("requires at least two hierarchy levels")
            if "prediction" in self.metadata.capabilities and not (
                referenced_set
                & set(
                    (
                        *detected.prediction_fields,
                        *detected.probability_fields,
                        *detected.target_fields,
                    )
                )
            ):
                issues.append("requires prediction, probability, or target fields")
            if (
                "embedding" in self.metadata.capabilities
                and len(referenced_set & set(detected.embedding_fields)) < 2
            ):
                issues.append("requires at least two embedding component fields")
        return VisualizationValidation(valid=not issues, issues=tuple(issues))

    def calculate_score(
        self, dataset: Dataset | None, intent: IntentTensor
    ) -> VisualizationScore:
        validation = self.validate(dataset, intent)
        score = 10.0
        reasons: list[str] = []
        normalized_task = intent.task.strip().casefold().replace(" ", "_")
        if normalized_task in self.metadata.supported_tasks:
            score += 38.0
            reasons.append(f"supports the {normalized_task} task")
        if self.metadata.visualization_id in {
            item.strip().casefold().replace(" ", "_")
            for item in intent.chart_preferences
        }:
            score += 24.0
            reasons.append("matches the requested visualization")
        requirements = self.metadata.field_requirements
        if len(intent.dimensions) == requirements.required_dimensions:
            score += 8.0
            reasons.append("dimension count is an exact match")
        elif len(intent.dimensions) >= requirements.required_dimensions:
            score += 4.0
            reasons.append("dimension requirements are satisfied")
        if len(intent.measures) == requirements.required_measures:
            score += 8.0
            reasons.append("measure count is an exact match")
        elif len(intent.measures) >= requirements.required_measures:
            score += 4.0
            reasons.append("measure requirements are satisfied")
        if dataset is not None:
            missing_cells = sum(
                item.count for item in dataset.profile.missing_value_summary
            )
            missing_ratio = missing_cells / max(
                1, dataset.row_count * dataset.column_count
            )
            score += max(0.0, 6.0 * (1.0 - missing_ratio))
            reasons.append(f"dataset missing-value ratio is {missing_ratio:.1%}")
            if "temporal" in self.metadata.capabilities and any(
                field in dataset.schema.temporal_columns for field in intent.dimensions
            ):
                score += 6.0
                reasons.append("a temporal field is available")
            if "geographic" in self.metadata.capabilities and _has_geography(dataset):
                score += 6.0
                reasons.append("geographic fields were detected")
            detected = detect_dataset_capabilities(dataset)
            specialized = {
                "hierarchical": detected.hierarchical_fields,
                "prediction": detected.prediction_fields,
                "embedding": detected.embedding_fields,
                "explainability": detected.prediction_fields,
                "statistical": detected.continuous_fields,
                "matrix": detected.continuous_fields,
            }
            for capability in self.metadata.capabilities:
                fields = specialized.get(capability, ())
                if fields:
                    score += 3.0
                    reasons.append(
                        f"detected {capability} fields: {', '.join(fields[:3])}"
                    )
        if not validation.valid:
            score = min(score, 20.0)
            reasons.extend(validation.issues)
        score = round(max(0.0, min(100.0, score)), 4)
        return VisualizationScore(
            visualization_id=self.metadata.visualization_id,
            score=score,
            confidence=self.estimate_confidence(score),
            reasons=tuple(reasons or ("registered fallback visualization",)),
            assumptions=tuple(validation.issues),
            validation=validation,
        )

    def render(self) -> RendererConfiguration:
        return self.metadata.renderer_configuration

    def generate_explanation(self, score: VisualizationScore) -> str:
        return "; ".join(score.reasons)

    def generate_alternatives(self) -> tuple[str, ...]:
        return self._alternatives

    def estimate_confidence(self, score: float) -> float:
        if not isfinite(score):
            return 0.0
        return round(max(0.0, min(1.0, score / 100.0)), 4)


def _has_geography(
    dataset: Dataset,
    referenced_fields: set[str] | None = None,
) -> bool:
    names = {
        column.name.casefold().replace(" ", "_")
        for column in dataset.schema.columns
        if referenced_fields is None or column.name in referenced_fields
    }
    return bool({"latitude", "lat"} & names and {"longitude", "lon", "lng"} & names)
