"""Deterministic text formatters for structured Explanation models."""

from enum import StrEnum

from app.explanations.models import Explanation
from app.explanations.templates import TemplateKey, TemplateManager


class FormatterMode(StrEnum):
    """Supported text views over the same Explanation model."""

    SHORT = "short"
    DETAILED = "detailed"
    DEVELOPER = "developer"


class ExplanationFormatter:
    """Render short, detailed, and developer-oriented explanation views."""

    def __init__(self, templates: TemplateManager | None = None) -> None:
        """Initialize formatting with reusable deterministic templates."""
        self._templates = templates or TemplateManager()

    def format(self, explanation: Explanation, mode: FormatterMode) -> str:
        """Render an Explanation using the selected formatter mode."""
        formatters = {
            FormatterMode.SHORT: self.short,
            FormatterMode.DETAILED: self.detailed,
            FormatterMode.DEVELOPER: self.developer,
        }
        return formatters[mode](explanation)

    def short(self, explanation: Explanation) -> str:
        """Render the concise explanation summary."""
        return explanation.summary

    def detailed(self, explanation: Explanation) -> str:
        """Render chronological decisions and user-facing validation evidence."""
        lines = [explanation.summary, "", "Decision steps:"]
        lines.extend(
            self._templates.render(
                TemplateKey.STEP_LINE,
                sequence=step.sequence,
                category=step.category.value,
                statement=step.statement,
            )
            for step in explanation.decision_steps
        )
        lines.extend(["", f"Chart rationale: {explanation.selected_chart_reason}"])

        if explanation.encoding_reasons:
            lines.extend(["", "Encoding rationale:"])
            lines.extend(
                self._templates.render(
                    TemplateKey.ENCODING_LINE,
                    channel=reason.channel.value,
                    field=reason.field,
                    role=reason.role.value,
                    reason=reason.reason,
                )
                for reason in explanation.encoding_reasons
            )

        lines.extend(
            [
                "",
                "Validation: "
                f"valid={explanation.validation_summary.is_valid}, "
                f"score={explanation.validation_summary.overall_score:.2f}",
            ]
        )
        self._append_items(lines, "Warnings", explanation.warnings)
        self._append_items(lines, "Recommendations", explanation.recommendations)
        return "\n".join(lines)

    def developer(self, explanation: Explanation) -> str:
        """Render detailed evidence plus search candidates and provenance metadata."""
        lines = [self.detailed(explanation), "", "Candidate search evidence:"]
        lines.extend(
            self._templates.render(
                TemplateKey.CANDIDATE_LINE,
                chart=candidate.chart.value,
                score=candidate.best_score,
                states=candidate.states_explored,
                selected=str(candidate.selected).lower(),
            )
            for candidate in explanation.heuristic_summary.candidate_charts
        )
        lines.extend(
            [
                "",
                "Metadata: "
                + self._templates.render(
                    TemplateKey.DEVELOPER_METADATA,
                    state_id=explanation.metadata.winning_state_id or "none",
                    trace_entries=explanation.metadata.trace_entries,
                    validation_rules=explanation.metadata.validation_rule_count,
                    consistent=str(explanation.metadata.inputs_consistent).lower(),
                ),
            ]
        )
        if explanation.metadata.consistency_notes:
            self._append_items(
                lines,
                "Consistency notes",
                explanation.metadata.consistency_notes,
            )
        return "\n".join(lines)

    @staticmethod
    def _append_items(lines: list[str], heading: str, items: list[str]) -> None:
        if not items:
            return
        lines.extend(["", f"{heading}:"])
        lines.extend(f"- {item}" for item in items)
