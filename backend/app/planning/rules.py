"""Centralized symbolic task-to-chart rules."""

from types import MappingProxyType

from app.planning.plan import ChartType

TASK_ALIASES = MappingProxyType(
    {
        "time_series": "trend",
        "temporal": "trend",
        "relationship": "correlation",
        "part_to_whole": "composition",
        "rank": "ranking",
    }
)

TASK_CHART_RULES = MappingProxyType(
    {
        "comparison": (ChartType.BAR, ChartType.HORIZONTAL_BAR),
        "trend": (ChartType.LINE, ChartType.BAR),
        "distribution": (ChartType.HISTOGRAM, ChartType.BAR),
        "correlation": (ChartType.SCATTER,),
        "ranking": (ChartType.HORIZONTAL_BAR, ChartType.BAR),
        "composition": (ChartType.STACKED_BAR, ChartType.PIE),
        "summary": (ChartType.BAR, ChartType.TABLE),
    }
)

DEFAULT_CHART_CANDIDATES = (ChartType.BAR, ChartType.TABLE)

CHART_NAME_ALIASES = MappingProxyType(
    {
        "bar_chart": ChartType.BAR,
        "horizontal_bar_chart": ChartType.HORIZONTAL_BAR,
        "line_chart": ChartType.LINE,
        "scatter_plot": ChartType.SCATTER,
        "stacked_bar_chart": ChartType.STACKED_BAR,
        "pie_chart": ChartType.PIE,
    }
)


class SymbolicRuleSet:
    """Resolve task and explicit preference rules from one centralized table."""

    def normalize_task(self, task: str) -> str:
        """Normalize task spelling and known synonyms."""
        normalized = task.strip().lower().replace("-", " ").replace(" ", "_")
        return TASK_ALIASES.get(normalized, normalized)

    def candidates_for(
        self,
        task: str,
        chart_preferences: list[str] | None = None,
    ) -> tuple[ChartType, ...]:
        """Return deterministic chart candidates ordered by symbolic priority."""
        normalized_task = self.normalize_task(task)
        rule_candidates = TASK_CHART_RULES.get(
            normalized_task,
            DEFAULT_CHART_CANDIDATES,
        )
        preferences = tuple(
            chart
            for preference in chart_preferences or []
            if (chart := self._parse_chart_name(preference)) is not None
        )
        ordered = (*preferences, *rule_candidates, ChartType.TABLE)
        return tuple(dict.fromkeys(ordered))

    def compatibility_rank(self, task: str, chart: ChartType) -> int | None:
        """Return a chart's zero-based position in the applicable task rule."""
        candidates = TASK_CHART_RULES.get(self.normalize_task(task))
        if candidates is None or chart not in candidates:
            return None
        return candidates.index(chart)

    def is_explicit_preference(
        self,
        chart: ChartType,
        chart_preferences: list[str] | None,
    ) -> bool:
        """Return whether the user/provider explicitly requested this chart."""
        return any(
            self._parse_chart_name(preference) is chart
            for preference in chart_preferences or []
        )

    @staticmethod
    def _parse_chart_name(value: str) -> ChartType | None:
        normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
        try:
            return ChartType(normalized)
        except ValueError:
            return CHART_NAME_ALIASES.get(normalized)
