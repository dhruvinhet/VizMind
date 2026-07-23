"""Renderer-neutral mapping and adapter-based specification generation."""

from app.rendering.adapter import RendererAdapter, RendererName, VegaLiteAdapter
from app.rendering.mapper import VisualizationPlanMapper
from app.rendering.renderer import RenderingEngine
from app.rendering.specification import (
    RenderableChartType,
    RenderableVisualization,
    RendererOutput,
)

__all__ = [
    "RenderableChartType",
    "RenderableVisualization",
    "RendererAdapter",
    "RendererName",
    "RendererOutput",
    "RenderingEngine",
    "VegaLiteAdapter",
    "VisualizationPlanMapper",
]
