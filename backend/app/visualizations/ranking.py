"""Validation-aware deterministic visualization candidate ranking."""

from math import sqrt

from app.data.dataset import Dataset
from app.models.intent import IntentTensor
from app.visualizations.models import VisualizationRecommendation
from app.visualizations.registry import VisualizationRegistry


class VisualizationRankingEngine:
    def __init__(self, registry: VisualizationRegistry) -> None:
        self._registry = registry

    def rank(
        self,
        intent: IntentTensor,
        dataset: Dataset | None = None,
        *,
        limit: int = 4,
    ) -> tuple[VisualizationRecommendation, ...]:
        analytics = _dataset_analytics(dataset, intent)
        scored = []
        for plugin in self._registry.installed():
            score = plugin.calculate_score(dataset, intent)
            adjustment = 0.0
            extra_reasons: tuple[str, ...] = ()
            if analytics.correlation is not None and plugin.metadata.category in {
                "relationship",
                "statistical",
            }:
                adjustment += abs(analytics.correlation) * 8.0
                extra_reasons += (
                    f"absolute Pearson correlation is {abs(analytics.correlation):.3f}",
                )
            if (
                analytics.distribution_asymmetry is not None
                and plugin.metadata.category == "distribution"
            ):
                adjustment += min(6.0, analytics.distribution_asymmetry * 3.0)
                extra_reasons += (
                    "distribution asymmetry signal is "
                    f"{analytics.distribution_asymmetry:.3f}",
                )
            if adjustment:
                total = round(min(100.0, score.score + adjustment), 4)
                score = score.model_copy(
                    update={
                        "score": total,
                        "confidence": plugin.estimate_confidence(total),
                        "reasons": (*score.reasons, *extra_reasons),
                    }
                )
            scored.append((plugin, score))
        valid = [(plugin, score) for plugin, score in scored if score.validation.valid]
        ordered = sorted(
            valid,
            key=lambda item: (-item[1].score, item[0].metadata.visualization_id),
        )
        return tuple(
            VisualizationRecommendation(
                visualization_id=plugin.metadata.visualization_id,
                display_name=plugin.metadata.display_name,
                confidence=score.confidence,
                score=score.score,
                reason=plugin.generate_explanation(score),
                assumptions=score.assumptions,
            )
            for plugin, score in ordered[:limit]
        )


class _Analytics:
    def __init__(
        self,
        correlation: float | None,
        distribution_asymmetry: float | None,
    ) -> None:
        self.correlation = correlation
        self.distribution_asymmetry = distribution_asymmetry


def _dataset_analytics(
    dataset: Dataset | None,
    intent: IntentTensor,
) -> _Analytics:
    if dataset is None:
        return _Analytics(None, None)
    numeric: dict[str, tuple[float, ...]] = {}
    for field in intent.measures[:2]:
        if field not in dataset.raw_dataframe.columns:
            continue
        numeric[field] = tuple(
            float(value)
            for value in dataset.raw_dataframe.column_values(field)
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        )
    correlation: float | None = None
    if len(intent.measures) >= 2:
        left_name, right_name = intent.measures[:2]
        if (
            left_name in dataset.raw_dataframe.columns
            and right_name in dataset.raw_dataframe.columns
        ):
            pairs = tuple(
                (float(left), float(right))
                for left, right in zip(
                    dataset.raw_dataframe.column_values(left_name),
                    dataset.raw_dataframe.column_values(right_name),
                    strict=True,
                )
                if isinstance(left, (int, float))
                and not isinstance(left, bool)
                and isinstance(right, (int, float))
                and not isinstance(right, bool)
            )
            correlation = _pearson(pairs)
    asymmetry: float | None = None
    if intent.measures and numeric.get(intent.measures[0]):
        statistics = next(
            (
                item.statistics
                for item in dataset.profile.numeric_statistics
                if item.column == intent.measures[0]
            ),
            None,
        )
        standard_deviation = (
            statistics.standard_deviation if statistics is not None else None
        )
        if (
            statistics is not None
            and statistics.mean is not None
            and statistics.median is not None
            and standard_deviation is not None
            and standard_deviation != 0.0
        ):
            asymmetry = abs(statistics.mean - statistics.median) / float(
                standard_deviation
            )
    return _Analytics(correlation, asymmetry)


def _pearson(pairs: tuple[tuple[float, float], ...]) -> float | None:
    if len(pairs) < 2:
        return None
    left_mean = sum(left for left, _ in pairs) / len(pairs)
    right_mean = sum(right for _, right in pairs) / len(pairs)
    numerator = sum((left - left_mean) * (right - right_mean) for left, right in pairs)
    left_spread = sum((left - left_mean) ** 2 for left, _ in pairs)
    right_spread = sum((right - right_mean) ** 2 for _, right in pairs)
    denominator = sqrt(left_spread * right_spread)
    return numerator / denominator if denominator else None
