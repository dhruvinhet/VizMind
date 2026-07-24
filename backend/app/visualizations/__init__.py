"""Extensible visualization capabilities, discovery, and ranking."""

from app.visualizations.base import (
    DeclarativeVisualizationPlugin,
    VisualizationPlugin,
)
from app.visualizations.catalog import create_default_visualization_registry
from app.visualizations.detection import (
    DatasetCapabilities,
    detect_dataset_capabilities,
)
from app.visualizations.models import (
    FieldRequirements,
    RendererConfiguration,
    VisualizationMetadata,
    VisualizationRecommendation,
    VisualizationScore,
    VisualizationValidation,
)
from app.visualizations.ranking import VisualizationRankingEngine
from app.visualizations.registry import (
    ENTRY_POINT_GROUP,
    VisualizationRegistry,
    VisualizationRegistryError,
)

__all__ = [
    "ENTRY_POINT_GROUP",
    "DeclarativeVisualizationPlugin",
    "DatasetCapabilities",
    "FieldRequirements",
    "RendererConfiguration",
    "VisualizationMetadata",
    "VisualizationPlugin",
    "VisualizationRankingEngine",
    "VisualizationRecommendation",
    "VisualizationRegistry",
    "VisualizationRegistryError",
    "VisualizationScore",
    "VisualizationValidation",
    "create_default_visualization_registry",
    "detect_dataset_capabilities",
]
