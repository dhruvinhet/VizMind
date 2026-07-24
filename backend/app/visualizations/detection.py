"""Deterministic visualization-oriented dataset capability detection."""

import re

from pydantic import BaseModel, ConfigDict

from app.data.dataset import Dataset


class DatasetCapabilities(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    temporal_fields: tuple[str, ...] = ()
    geographic_fields: tuple[str, ...] = ()
    hierarchical_fields: tuple[str, ...] = ()
    identifier_fields: tuple[str, ...] = ()
    categorical_fields: tuple[str, ...] = ()
    ordinal_fields: tuple[str, ...] = ()
    continuous_fields: tuple[str, ...] = ()
    currency_fields: tuple[str, ...] = ()
    percentage_fields: tuple[str, ...] = ()
    confidence_interval_fields: tuple[str, ...] = ()
    prediction_fields: tuple[str, ...] = ()
    target_fields: tuple[str, ...] = ()
    probability_fields: tuple[str, ...] = ()
    cluster_fields: tuple[str, ...] = ()
    embedding_fields: tuple[str, ...] = ()


def detect_dataset_capabilities(dataset: Dataset) -> DatasetCapabilities:
    names = tuple(column.name for column in dataset.schema.columns)
    return DatasetCapabilities(
        temporal_fields=dataset.schema.temporal_columns,
        geographic_fields=_matching(
            names,
            r"(^|_)(lat|latitude|lon|lng|longitude|country|state|province|region|"
            r"city|county|postal|postcode|zip|geohash)($|_)",
        ),
        hierarchical_fields=_matching(
            names,
            r"(^|_)(parent|child|level|depth|path|hierarchy|category|subcategory)($|_)",
        ),
        identifier_fields=dataset.schema.identifier_columns,
        categorical_fields=dataset.schema.categorical_columns,
        ordinal_fields=_matching(
            names,
            r"(^|_)(rank|grade|rating|priority|severity|stage|level|order)($|_)",
        ),
        continuous_fields=dataset.schema.numeric_columns,
        currency_fields=_matching(
            names,
            r"(^|_)(amount|revenue|sales|price|cost|profit|income|expense|currency)($|_)",
        ),
        percentage_fields=_matching(
            names,
            r"(%|percent|percentage|ratio|rate|share|proportion)",
        ),
        confidence_interval_fields=_matching(
            names,
            r"(^|_)(ci|confidence|lower|upper|stderr|standard_error|margin_error)($|_)",
        ),
        prediction_fields=_matching(names, r"(^|_)(prediction|predicted|y_pred)($|_)"),
        target_fields=_matching(
            names, r"(^|_)(target|actual|label|outcome|y_true)($|_)"
        ),
        probability_fields=_matching(
            names, r"(^|_)(probability|prob|confidence|score)($|_)"
        ),
        cluster_fields=_matching(names, r"(^|_)(cluster|segment|cohort)($|_)"),
        embedding_fields=_matching(
            names,
            r"(^|_)(embedding|component|pca|tsne|t_sne|umap)(_|$)",
        ),
    )


def _matching(names: tuple[str, ...], pattern: str) -> tuple[str, ...]:
    compiled = re.compile(pattern, re.IGNORECASE)
    return tuple(name for name in names if compiled.search(_normalize(name)))


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9%]+", "_", value.casefold()).strip("_")
