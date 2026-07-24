"""Renderer adapter abstraction and deterministic Vega-Lite implementation."""

import json
from abc import ABC, abstractmethod
from enum import StrEnum
from typing import Any

from app.rendering.exceptions import (
    RendererIssue,
    RendererValidationError,
    UnsupportedChartError,
)
from app.rendering.mappings import (
    EXPECTED_CHANNEL_ROLES,
    REQUIRED_CHANNELS,
    SUPPORTED_CHANNELS,
    VEGA_AGGREGATION_MAPPINGS,
    VEGA_MARK_MAPPINGS,
)
from app.rendering.specification import (
    RenderableChartType,
    RenderableEncoding,
    RenderableEncodingRole,
    RenderableVisualization,
    RenderChannel,
    RendererOutput,
    RenderFilter,
)

VEGA_LITE_SCHEMA = "https://vega.github.io/schema/vega-lite/v5.json"
VEGA_LITE_MEDIA_TYPE = "application/vnd.vegalite.v5+json"


class RendererName(StrEnum):
    """Stable registry identifiers for renderer adapters."""

    VEGA_LITE = "vega_lite"


class RendererAdapter(ABC):
    """Contract implemented by every renderer-specific adapter."""

    @property
    @abstractmethod
    def name(self) -> RendererName:
        """Return the stable renderer registry name."""

    @abstractmethod
    def render(self, visualization: RenderableVisualization) -> RendererOutput:
        """Validate and convert a renderer-neutral visualization."""


class VegaLiteAdapter(RendererAdapter):
    """Convert renderer-neutral visualizations into deterministic Vega-Lite JSON."""

    @property
    def name(self) -> RendererName:
        """Return the Vega-Lite registry name."""
        return RendererName.VEGA_LITE

    def render(self, visualization: RenderableVisualization) -> RendererOutput:
        """Validate and generate a deterministic Vega-Lite v5 specification."""
        self._validate(visualization)
        specification = self._build_specification(visualization)
        return RendererOutput(
            renderer=self.name.value,
            media_type=VEGA_LITE_MEDIA_TYPE,
            specification=specification,
        )

    def _validate(self, visualization: RenderableVisualization) -> None:
        chart = visualization.chart_type
        if (
            not isinstance(chart, RenderableChartType)
            or chart not in VEGA_MARK_MAPPINGS
        ):
            issue = RendererIssue(
                code="unsupported_chart",
                message=f"Vega-Lite does not support chart type '{chart}'",
                affected_fields=["chart_type"],
            )
            raise UnsupportedChartError([issue])

        issues: list[RendererIssue] = []
        for channel in REQUIRED_CHANNELS[chart]:
            if channel not in visualization.encodings:
                issues.append(
                    RendererIssue(
                        code="missing_encoding",
                        message=(
                            f"Chart '{chart.value}' requires '{channel.value}' encoding"
                        ),
                        affected_fields=[f"encodings.{channel.value}"],
                    )
                )

        expected_roles = EXPECTED_CHANNEL_ROLES[chart]
        for channel, expected_role in expected_roles.items():
            encoding = visualization.encodings.get(channel)
            if encoding is not None and encoding.role is not expected_role:
                issues.append(
                    RendererIssue(
                        code="incompatible_encoding_role",
                        message=(
                            f"Channel '{channel.value}' requires role "
                            f"'{expected_role.value}' for chart '{chart.value}'"
                        ),
                        affected_fields=[f"encodings.{channel.value}.role"],
                    )
                )

        unsupported = sorted(
            set(visualization.encodings) - SUPPORTED_CHANNELS[chart],
            key=lambda channel: channel.value,
        )
        if unsupported:
            issues.append(
                RendererIssue(
                    code="unsupported_encoding_combination",
                    message=f"Chart '{chart.value}' contains unsupported encodings",
                    affected_fields=[
                        f"encodings.{channel.value}" for channel in unsupported
                    ],
                )
            )

        if chart is RenderableChartType.TABLE and not visualization.encodings:
            issues.append(
                RendererIssue(
                    code="empty_table",
                    message="Table placeholder requires at least one encoding",
                    affected_fields=["encodings"],
                )
            )
        if chart is RenderableChartType.STACKED_BAR:
            grouping = visualization.encodings.get(
                RenderChannel.COLOR
            ) or visualization.encodings.get(RenderChannel.FACET)
            if (
                grouping is None
                or grouping.role is not RenderableEncodingRole.DIMENSION
            ):
                issues.append(
                    RendererIssue(
                        code="missing_stack_group",
                        message=(
                            "Stacked bar requires a color or facet grouping dimension"
                        ),
                        affected_fields=["encodings.color", "encodings.facet"],
                    )
                )
        if chart is RenderableChartType.SCATTER:
            x_encoding = visualization.encodings.get(RenderChannel.X)
            y_encoding = visualization.encodings.get(RenderChannel.Y)
            if (
                x_encoding is not None
                and y_encoding is not None
                and x_encoding.field == y_encoding.field
            ):
                issues.append(
                    RendererIssue(
                        code="duplicate_scatter_measure",
                        message="Scatter plot requires two distinct measure fields",
                        affected_fields=["encodings.x.field", "encodings.y.field"],
                    )
                )

        issues.extend(self._aggregation_issues(visualization))
        issues.extend(self._filter_issues(visualization))
        if len(visualization.sorting) > 1:
            issues.append(
                RendererIssue(
                    code="unsupported_multiple_sorting",
                    message="Vega-Lite adapter supports one renderer-level sort",
                    affected_fields=["sorting"],
                )
            )
        if issues:
            raise RendererValidationError(issues)

    @staticmethod
    def _aggregation_issues(
        visualization: RenderableVisualization,
    ) -> list[RendererIssue]:
        measure_encodings = {
            encoding.field: encoding
            for encoding in visualization.encodings.values()
            if encoding.role is RenderableEncodingRole.MEASURE
        }
        declared = {
            aggregation.measure: aggregation.function
            for aggregation in visualization.aggregations
        }
        issues: list[RendererIssue] = []
        for measure, function in sorted(declared.items()):
            encoding = measure_encodings.get(measure)
            if encoding is None or encoding.aggregation != function:
                issues.append(
                    RendererIssue(
                        code="incomplete_aggregation_mapping",
                        message=f"Aggregation for '{measure}' is not fully encoded",
                        affected_fields=["aggregations", "encodings"],
                    )
                )
        for measure, encoding in sorted(measure_encodings.items()):
            if (
                encoding.aggregation is not None
                and declared.get(measure) != encoding.aggregation
            ):
                issues.append(
                    RendererIssue(
                        code="undeclared_encoding_aggregation",
                        message=f"Encoding aggregation for '{measure}' is undeclared",
                        affected_fields=["aggregations", "encodings"],
                    )
                )
        return issues

    @staticmethod
    def _filter_issues(
        visualization: RenderableVisualization,
    ) -> list[RendererIssue]:
        issues: list[RendererIssue] = []
        for index, filter_spec in enumerate(visualization.filters):
            if filter_spec.operator in {"in", "not_in"} and not isinstance(
                filter_spec.value, list
            ):
                issues.append(
                    RendererIssue(
                        code="invalid_filter_value",
                        message=(
                            f"Filter operator '{filter_spec.operator}' requires a list"
                        ),
                        affected_fields=[f"filters.{index}.value"],
                    )
                )
            if filter_spec.operator == "between" and (
                not isinstance(filter_spec.value, list) or len(filter_spec.value) != 2
            ):
                issues.append(
                    RendererIssue(
                        code="invalid_filter_value",
                        message="Filter operator 'between' requires a two-item list",
                        affected_fields=[f"filters.{index}.value"],
                    )
                )
        return issues

    def _build_specification(
        self,
        visualization: RenderableVisualization,
    ) -> dict[str, Any]:
        if (
            visualization.visualization_id
            and visualization.renderer_configuration is not None
            and visualization.visualization_id != visualization.chart_type.value
        ):
            return self._plugin_specification(visualization)
        chart = visualization.chart_type
        specification: dict[str, Any] = {
            "$schema": VEGA_LITE_SCHEMA,
            "description": visualization.description or "VizMind visualization",
            "data": {"name": "source"},
            "mark": {"type": VEGA_MARK_MAPPINGS[chart]},
        }
        if visualization.title:
            specification["title"] = visualization.title

        if chart is RenderableChartType.HISTOGRAM:
            specification["encoding"] = self._histogram_encoding(visualization)
        elif chart is RenderableChartType.PIE:
            specification["encoding"] = self._pie_encoding(visualization)
        elif chart is RenderableChartType.TABLE:
            specification["encoding"] = self._table_encoding(visualization)
        else:
            specification["encoding"] = self._standard_encoding(visualization)

        transforms = [
            self._filter_transform(filter_spec) for filter_spec in visualization.filters
        ]
        if transforms:
            specification["transform"] = transforms
        self._apply_sorting(specification["encoding"], visualization)
        return specification

    def _plugin_specification(
        self,
        visualization: RenderableVisualization,
    ) -> dict[str, Any]:
        """Build Vega-Lite from plugin-declared geometry and strategy metadata."""
        configuration = visualization.renderer_configuration
        assert configuration is not None
        strategy = str(configuration.options.get("strategy", "standard"))
        category = str(configuration.options.get("category", "general"))
        dimensions, measures = self._available_fields(visualization)
        mark = configuration.mark
        mark_spec: Any = {"type": mark} if isinstance(mark, str) else mark
        specification: dict[str, Any] = {
            "$schema": VEGA_LITE_SCHEMA,
            "description": visualization.description or "VizMind visualization",
            "data": {"name": "source"},
            "mark": mark_spec,
            "encoding": self._plugin_encoding(dimensions, measures, category),
        }
        if visualization.title:
            specification["title"] = visualization.title
        if strategy == "histogram" and measures:
            specification["encoding"] = {
                "x": {"field": measures[0].field, "type": "quantitative", "bin": True},
                "y": {"aggregate": "count", "type": "quantitative"},
            }
        elif strategy == "arc" and dimensions and measures:
            specification["encoding"] = {
                "theta": self._vega_encoding(measures[0]),
                "color": self._vega_encoding(dimensions[0]),
                "tooltip": [
                    self._vega_encoding(dimensions[0]),
                    self._vega_encoding(measures[0]),
                ],
            }
        elif strategy == "normalized_stack" and dimensions and measures:
            specification["encoding"] = self._plugin_encoding(
                dimensions, measures, category
            )
            specification["encoding"]["y"]["stack"] = "normalize"
        elif strategy == "density" and measures:
            groupby = [dimensions[0].field] if dimensions else []
            specification["transform"] = [
                {"density": measures[0].field, "groupby": groupby}
            ]
            specification["encoding"] = {
                "x": {"field": "value", "type": "quantitative"},
                "y": {"field": "density", "type": "quantitative"},
            }
            if dimensions:
                specification["encoding"]["color"] = self._vega_encoding(dimensions[0])
        elif strategy == "ecdf" and measures:
            field = measures[0].field
            specification["transform"] = [
                {
                    "window": [{"op": "row_number", "as": "rank"}],
                    "sort": [{"field": field}],
                },
                {"joinaggregate": [{"op": "count", "as": "count"}]},
                {"calculate": "datum.rank / datum.count", "as": "ecdf"},
            ]
            specification["encoding"] = {
                "x": {"field": field, "type": "quantitative"},
                "y": {"field": "ecdf", "type": "quantitative"},
            }
        elif strategy == "regression" and len(measures) >= 2:
            x_field, y_field = measures[0].field, measures[1].field
            specification.pop("mark", None)
            specification.pop("encoding", None)
            specification["layer"] = [
                {
                    "mark": {"type": "point", "opacity": 0.55},
                    "encoding": {
                        "x": {"field": x_field, "type": "quantitative"},
                        "y": {"field": y_field, "type": "quantitative"},
                    },
                },
                {
                    "transform": [{"regression": y_field, "on": x_field}],
                    "mark": {"type": "line", "color": "#7c3aed"},
                    "encoding": {
                        "x": {"field": x_field, "type": "quantitative"},
                        "y": {"field": y_field, "type": "quantitative"},
                    },
                },
            ]
        elif strategy == "lollipop" and dimensions and measures:
            encoding = self._plugin_encoding(dimensions, measures, category)
            specification.pop("mark", None)
            specification.pop("encoding", None)
            specification["layer"] = [
                {"mark": {"type": "rule", "strokeWidth": 2}, "encoding": encoding},
                {
                    "mark": {"type": "point", "filled": True, "size": 70},
                    "encoding": encoding,
                },
            ]
        elif strategy == "waterfall" and dimensions and measures:
            field = measures[0].field
            specification["transform"] = [
                {"window": [{"op": "sum", "field": field, "as": "end"}]},
                {"calculate": f"datum.end - datum[{json.dumps(field)}]", "as": "start"},
            ]
            specification["encoding"] = {
                "x": self._vega_encoding(dimensions[0]),
                "y": {"field": "start", "type": "quantitative"},
                "y2": {"field": "end"},
                "color": {
                    "condition": {
                        "test": f"datum[{json.dumps(field)}] < 0",
                        "value": "#dc2626",
                    },
                    "value": "#16a34a",
                },
            }
        elif strategy == "calendar" and dimensions and measures:
            field = dimensions[0].field
            specification["transform"] = [
                {"timeUnit": "yearmonthdate", "field": field, "as": "day"},
                {"timeUnit": "day", "field": field, "as": "weekday"},
                {"timeUnit": "week", "field": field, "as": "week"},
            ]
            specification["encoding"] = {
                "x": {"field": "week", "type": "ordinal"},
                "y": {"field": "weekday", "type": "ordinal"},
                "color": self._vega_encoding(measures[0]),
                "tooltip": [
                    {"field": "day", "type": "temporal"},
                    self._vega_encoding(measures[0]),
                ],
            }
        elif strategy == "matrix" and len(dimensions) >= 2 and measures:
            specification["encoding"] = {
                "x": self._vega_encoding(dimensions[0]),
                "y": self._vega_encoding(dimensions[1]),
                "color": self._vega_encoding(measures[0]),
                "tooltip": [
                    self._vega_encoding(item) for item in (*dimensions[:2], measures[0])
                ],
            }
        transforms = [
            self._filter_transform(filter_spec) for filter_spec in visualization.filters
        ]
        if transforms:
            specification.setdefault("transform", []).extend(transforms)
        result_encoding = specification.get("encoding")
        if isinstance(result_encoding, dict):
            self._apply_sorting(result_encoding, visualization)
        return specification

    @staticmethod
    def _available_fields(
        visualization: RenderableVisualization,
    ) -> tuple[tuple[RenderableEncoding, ...], tuple[RenderableEncoding, ...]]:
        fields = visualization.available_encodings or tuple(
            visualization.encodings.values()
        )
        dimensions = tuple(
            field for field in fields if field.role is RenderableEncodingRole.DIMENSION
        )
        measures = tuple(
            field for field in fields if field.role is RenderableEncodingRole.MEASURE
        )
        return dimensions, measures

    def _plugin_encoding(
        self,
        dimensions: tuple[RenderableEncoding, ...],
        measures: tuple[RenderableEncoding, ...],
        category: str,
    ) -> dict[str, Any]:
        if category == "geographic":
            by_name = {
                item.field.casefold().replace(" ", "_"): item
                for item in (*dimensions, *measures)
            }
            latitude = next(
                (by_name[key] for key in ("latitude", "lat") if key in by_name), None
            )
            longitude = next(
                (by_name[key] for key in ("longitude", "lon", "lng") if key in by_name),
                None,
            )
            if latitude is not None and longitude is not None:
                result: dict[str, Any] = {
                    "longitude": {"field": longitude.field, "type": "quantitative"},
                    "latitude": {"field": latitude.field, "type": "quantitative"},
                }
                remaining = [
                    item for item in measures if item not in {latitude, longitude}
                ]
                if remaining:
                    result["size"] = self._vega_encoding(remaining[0])
                return result
        if dimensions and measures:
            result = {
                "x": self._vega_encoding(dimensions[0]),
                "y": self._vega_encoding(measures[0]),
            }
            if len(dimensions) > 1:
                result["color"] = self._vega_encoding(dimensions[1])
            if len(measures) > 1:
                result["size"] = self._vega_encoding(measures[1])
            return result
        if len(measures) >= 2:
            return {
                "x": self._vega_encoding(measures[0]),
                "y": self._vega_encoding(measures[1]),
                **(
                    {"size": self._vega_encoding(measures[2])}
                    if len(measures) > 2
                    else {}
                ),
            }
        if measures:
            return {
                "x": self._vega_encoding(measures[0]),
                "y": {"aggregate": "count", "type": "quantitative"},
            }
        if dimensions:
            return {
                "x": self._vega_encoding(dimensions[0]),
                "y": {"aggregate": "count", "type": "quantitative"},
                **(
                    {"color": self._vega_encoding(dimensions[1])}
                    if len(dimensions) > 1
                    else {}
                ),
            }
        return {}

    def _standard_encoding(
        self,
        visualization: RenderableVisualization,
    ) -> dict[str, Any]:
        encoding: dict[str, Any] = {}
        channel_names = {
            RenderChannel.X: "x",
            RenderChannel.Y: "y",
            RenderChannel.COLOR: "color",
            RenderChannel.SIZE: "size",
            RenderChannel.FACET: "column",
        }
        for channel in RenderChannel:
            renderable = visualization.encodings.get(channel)
            if renderable is not None:
                encoding[channel_names[channel]] = self._vega_encoding(renderable)

        if visualization.chart_type is RenderableChartType.STACKED_BAR:
            grouping = visualization.encodings.get(RenderChannel.COLOR)
            if grouping is None:
                grouping = visualization.encodings[RenderChannel.FACET]
                encoding["color"] = self._vega_encoding(grouping)
                encoding.pop("column", None)
            encoding["y"]["stack"] = "zero"
        return encoding

    def _histogram_encoding(
        self,
        visualization: RenderableVisualization,
    ) -> dict[str, Any]:
        x_encoding = visualization.encodings[RenderChannel.X]
        return {
            "x": {
                "field": x_encoding.field,
                "type": "quantitative",
                "bin": True,
            },
            "y": {"aggregate": "count", "type": "quantitative"},
        }

    def _pie_encoding(
        self,
        visualization: RenderableVisualization,
    ) -> dict[str, Any]:
        dimension = visualization.encodings[RenderChannel.X]
        measure = visualization.encodings[RenderChannel.Y]
        return {
            "theta": self._vega_encoding(measure),
            "color": self._vega_encoding(dimension),
        }

    def _table_encoding(
        self,
        visualization: RenderableVisualization,
    ) -> dict[str, Any]:
        first = next(
            visualization.encodings[channel]
            for channel in RenderChannel
            if channel in visualization.encodings
        )
        return {"text": self._vega_encoding(first)}

    @staticmethod
    def _vega_encoding(encoding: RenderableEncoding) -> dict[str, Any]:
        result: dict[str, Any] = {
            "field": encoding.field,
            "type": (
                "quantitative"
                if encoding.role is RenderableEncodingRole.MEASURE
                else "nominal"
            ),
        }
        if encoding.aggregation:
            result["aggregate"] = VEGA_AGGREGATION_MAPPINGS[encoding.aggregation]
            if encoding.aggregation == "count":
                result.pop("field", None)
        return result

    @staticmethod
    def _filter_transform(filter_spec: RenderFilter) -> dict[str, Any]:
        field = filter_spec.field
        value = filter_spec.value
        operator = filter_spec.operator
        if operator == "eq":
            predicate: Any = {"field": field, "equal": value}
        elif operator == "ne":
            predicate = {"not": {"field": field, "equal": value}}
        elif operator in {"gt", "gte", "lt", "lte"}:
            predicate = {"field": field, operator: value}
        elif operator == "in":
            predicate = {"field": field, "oneOf": value}
        elif operator == "not_in":
            predicate = {"not": {"field": field, "oneOf": value}}
        elif operator == "between":
            predicate = {"field": field, "range": value}
        else:
            field_json = json.dumps(field, ensure_ascii=False)
            value_json = json.dumps(str(value), ensure_ascii=False)
            predicate = {
                "expr": f"indexof(toString(datum[{field_json}]), {value_json}) >= 0"
            }
        return {"filter": predicate}

    @staticmethod
    def _apply_sorting(
        encoding: dict[str, Any],
        visualization: RenderableVisualization,
    ) -> None:
        if not visualization.sorting:
            return
        sort = visualization.sorting[0]
        for channel_spec in encoding.values():
            if (
                isinstance(channel_spec, dict)
                and channel_spec.get("field") == sort.field
            ):
                channel_spec["sort"] = sort.direction
                return
        for channel_name in ("x", "y", "color"):
            channel_spec = encoding.get(channel_name)
            if isinstance(channel_spec, dict) and channel_spec.get("type") == "nominal":
                channel_spec["sort"] = {
                    "field": sort.field,
                    "order": sort.direction,
                }
                return
