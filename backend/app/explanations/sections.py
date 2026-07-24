"""Evidence-derived builders for structured explanation sections."""

from collections import defaultdict

from app.constraints.report import ValidationReport
from app.explanations.models import (
    CandidateEvaluation,
    DecisionCategory,
    DecisionStep,
    EncodingReason,
    Explanation,
    ExplanationMetadata,
    HeuristicSummary,
    ValidationExplanation,
)
from app.explanations.templates import TemplateKey, TemplateManager
from app.models.intent import IntentTensor
from app.planning.plan import ChartType, EncodingSpec, VisualizationPlan
from app.planning.trace import EncodingChannel, SearchTrace, SearchTraceEntry


class ExplanationSections:
    """Build explanation sections exclusively from supplied symbolic evidence."""

    def __init__(self, templates: TemplateManager | None = None) -> None:
        """Initialize section generation with deterministic templates."""
        self._templates = templates or TemplateManager()

    def build(
        self,
        intent: IntentTensor,
        plan: VisualizationPlan,
        trace: SearchTrace,
        validation: ValidationReport,
    ) -> Explanation:
        """Build all structured explanation sections without modifying inputs."""
        winning_path = self._winning_path(plan, trace)
        selected_entry = winning_path[-1] if winning_path else None
        consistency_notes = self._consistency_notes(plan, trace, selected_entry)
        chart_reason = self._chart_reason(plan, winning_path, selected_entry)
        candidates = self._candidate_evaluations(plan, trace, chart_reason)
        encoding_reasons = self._encoding_reasons(plan, winning_path)
        validation_summary = self._validation_summary(validation)
        decision_steps = self._decision_steps(
            intent,
            plan,
            trace,
            validation_summary,
            winning_path,
            chart_reason,
            candidates,
        )
        warnings = self._deduplicate(
            [
                *plan.warnings,
                *(issue.message for issue in validation.warnings),
                *consistency_notes,
            ]
        )
        recommendations = self._deduplicate(
            [issue.message for issue in validation.recommendations]
        )

        summary = self._templates.render(
            TemplateKey.SUMMARY,
            task=intent.task,
            chart=plan.visualization_id or plan.recommended_chart.value,
            validation_score=validation.overall_score,
        )
        winning_score = (
            selected_entry.heuristic_score
            if selected_entry is not None
            else plan.planner_metadata.heuristic_score
        )
        return Explanation(
            summary=summary,
            decision_steps=decision_steps,
            selected_chart_reason=chart_reason,
            encoding_reasons=encoding_reasons,
            heuristic_summary=HeuristicSummary(
                winning_score=winning_score,
                states_explored=len(trace.entries),
                candidate_charts=candidates,
                winning_reason=chart_reason,
            ),
            validation_summary=validation_summary,
            warnings=warnings,
            recommendations=recommendations,
            metadata=ExplanationMetadata(
                winning_state_id=(
                    selected_entry.state_id if selected_entry is not None else None
                ),
                trace_entries=len(trace.entries),
                decision_step_count=len(decision_steps),
                validation_rule_count=len(validation.rule_results),
                inputs_consistent=not consistency_notes,
                consistency_notes=consistency_notes,
            ),
        )

    def _decision_steps(
        self,
        intent: IntentTensor,
        plan: VisualizationPlan,
        trace: SearchTrace,
        validation: ValidationExplanation,
        winning_path: tuple[SearchTraceEntry, ...],
        chart_reason: str,
        candidates: list[CandidateEvaluation],
    ) -> list[DecisionStep]:
        steps: list[DecisionStep] = []

        if intent.reasoning:
            intent_statement = self._templates.render(
                TemplateKey.INTENT_WITH_REASON,
                task=intent.task,
                confidence=intent.confidence,
                reasoning=intent.reasoning,
            )
        else:
            intent_statement = self._templates.render(
                TemplateKey.INTENT_WITHOUT_REASON,
                task=intent.task,
                confidence=intent.confidence,
            )
        self._append_step(
            steps,
            DecisionCategory.INTENT,
            intent_statement,
            [f"Original query: {intent.original_query}"],
        )

        if trace.entries:
            candidate_names = (
                ", ".join(candidate.chart.value for candidate in candidates) or "none"
            )
            search_statement = self._templates.render(
                TemplateKey.SEARCH,
                states=len(trace.entries),
                candidates=candidate_names,
            )
            search_evidence = [candidate.outcome_reason for candidate in candidates]
        else:
            search_statement = self._templates.render(TemplateKey.SEARCH_EMPTY)
            search_evidence = []
        self._append_step(
            steps,
            DecisionCategory.SEARCH,
            search_statement,
            search_evidence,
        )

        selected_state_id = winning_path[-1].state_id if winning_path else None
        self._append_step(
            steps,
            DecisionCategory.CHART,
            chart_reason,
            [
                "Recommended visualization: "
                f"{plan.visualization_id or plan.recommended_chart.value}"
            ],
            selected_state_id,
        )

        for entry in winning_path:
            is_chart_action = entry.action_applied.startswith("select_chart:")
            if entry.action_applied == "initialize" or is_chart_action:
                continue
            category = self._category_for_action(entry.action_applied)
            action_reason = entry.reason.split(";", maxsplit=1)[0]
            statement = self._templates.render(
                TemplateKey.ACTION,
                action_reason=action_reason,
            )
            self._append_step(
                steps,
                category,
                statement,
                [entry.reason],
                entry.state_id,
            )

        validation_template = (
            TemplateKey.VALIDATION_PASSED
            if validation.is_valid
            else TemplateKey.VALIDATION_FAILED
        )
        validation_statement = self._templates.render(
            validation_template,
            passed=validation.rules_passed,
            failed=validation.rules_failed,
            executed=validation.rules_executed,
            score=validation.overall_score,
        )
        validation_evidence = [
            *validation.errors,
            *validation.warnings,
            *validation.recommendations,
        ]
        self._append_step(
            steps,
            DecisionCategory.VALIDATION,
            validation_statement,
            validation_evidence,
        )
        return steps

    def _chart_reason(
        self,
        plan: VisualizationPlan,
        winning_path: tuple[SearchTraceEntry, ...],
        selected_entry: SearchTraceEntry | None,
    ) -> str:
        recommendation = next(
            (
                item
                for item in plan.recommendations
                if item.visualization_id
                == (plan.visualization_id or plan.recommended_chart.value)
            ),
            None,
        )
        if recommendation is not None and selected_entry is not None:
            identity = (
                f"'{recommendation.visualization_id}' "
                f"({recommendation.display_name})"
            )
            return (
                f"The visualization registry ranked {identity} "
                f"first with score {recommendation.score:.2f} and confidence "
                f"{recommendation.confidence:.2f}. Symbolic encoding score "
                f"{selected_entry.heuristic_score:.2f}. {recommendation.reason}"
            )
        if selected_entry is None:
            return self._templates.render(
                TemplateKey.CHART_NO_TRACE,
                chart=plan.recommended_chart.value,
            )
        chart_entry = next(
            (
                entry
                for entry in winning_path
                if entry.action_applied.startswith("select_chart:")
            ),
            None,
        )
        evidence = (
            chart_entry.reason if chart_entry is not None else selected_entry.reason
        )
        return self._templates.render(
            TemplateKey.CHART_WINNER,
            chart=plan.recommended_chart.value,
            score=selected_entry.heuristic_score,
            evidence=evidence,
        )

    def _candidate_evaluations(
        self,
        plan: VisualizationPlan,
        trace: SearchTrace,
        chart_reason: str,
    ) -> list[CandidateEvaluation]:
        entries_by_chart: dict[ChartType, list[SearchTraceEntry]] = defaultdict(list)
        for entry in trace.entries:
            if entry.selected_chart is not None:
                entries_by_chart[entry.selected_chart].append(entry)

        best_scores = {
            chart: max(entry.heuristic_score for entry in entries)
            for chart, entries in entries_by_chart.items()
        }
        winning_score = best_scores.get(
            plan.recommended_chart,
            plan.planner_metadata.heuristic_score,
        )
        candidates: list[CandidateEvaluation] = []
        for chart, entries in entries_by_chart.items():
            score = best_scores[chart]
            selected = chart == plan.recommended_chart
            if selected:
                outcome = chart_reason
            elif score < winning_score:
                outcome = self._templates.render(
                    TemplateKey.ALTERNATIVE_LOST,
                    alternative=chart.value,
                    alternative_score=score,
                    winner=plan.recommended_chart.value,
                    winner_score=winning_score,
                )
            else:
                outcome = self._templates.render(
                    TemplateKey.ALTERNATIVE_TIE,
                    alternative=chart.value,
                    winner=plan.recommended_chart.value,
                    winner_score=winning_score,
                )
            candidates.append(
                CandidateEvaluation(
                    chart=chart,
                    best_score=score,
                    states_explored=len(entries),
                    selected=selected,
                    outcome_reason=outcome,
                )
            )
        return sorted(
            candidates,
            key=lambda candidate: (-candidate.best_score, candidate.chart.value),
        )

    def _encoding_reasons(
        self,
        plan: VisualizationPlan,
        winning_path: tuple[SearchTraceEntry, ...],
    ) -> list[EncodingReason]:
        reasons: list[EncodingReason] = []
        for channel, encoding, action_prefix in (
            (EncodingChannel.X, plan.x_encoding, "assign_x:"),
            (EncodingChannel.Y, plan.y_encoding, "assign_y:"),
            (EncodingChannel.COLOR, plan.color_encoding, "assign_color:"),
            (EncodingChannel.SIZE, plan.size_encoding, "assign_size:"),
            (EncodingChannel.FACET, plan.facet_encoding, "assign_facet:"),
        ):
            if encoding is None:
                continue
            entry = next(
                (
                    item
                    for item in winning_path
                    if item.action_applied.startswith(action_prefix)
                ),
                None,
            )
            reasons.append(self._encoding_reason(channel, encoding, entry))
        return reasons

    def _encoding_reason(
        self,
        channel: EncodingChannel,
        encoding: EncodingSpec,
        entry: SearchTraceEntry | None,
    ) -> EncodingReason:
        if entry is None:
            reason = self._templates.render(
                TemplateKey.ENCODING_NO_TRACE,
                channel=channel.value,
                field=encoding.field,
                role=encoding.role.value,
            )
        else:
            evidence = entry.reason.split(";", maxsplit=1)[0]
            reason = self._templates.render(
                TemplateKey.ENCODING,
                channel=channel.value,
                field=encoding.field,
                role=encoding.role.value,
                evidence=evidence,
            )
        return EncodingReason(
            channel=channel,
            field=encoding.field,
            role=encoding.role,
            reason=reason,
            evidence_state_id=entry.state_id if entry is not None else None,
        )

    @staticmethod
    def _winning_path(
        plan: VisualizationPlan,
        trace: SearchTrace,
    ) -> tuple[SearchTraceEntry, ...]:
        by_id = {entry.state_id: entry for entry in trace.entries}
        selected_id = trace.selected_state_id or plan.planner_metadata.selected_state_id
        selected = by_id.get(selected_id)
        if selected is None:
            return ()

        path: list[SearchTraceEntry] = []
        visited: set[str] = set()
        current: SearchTraceEntry | None = selected
        while current is not None and current.state_id not in visited:
            path.append(current)
            visited.add(current.state_id)
            current = by_id.get(current.parent_id) if current.parent_id else None
        return tuple(reversed(path))

    @staticmethod
    def _validation_summary(report: ValidationReport) -> ValidationExplanation:
        return ValidationExplanation(
            is_valid=report.is_valid,
            overall_score=report.overall_score,
            errors=[f"{issue.rule_id}: {issue.message}" for issue in report.errors],
            warnings=[f"{issue.rule_id}: {issue.message}" for issue in report.warnings],
            recommendations=[
                f"{issue.rule_id}: {issue.message}" for issue in report.recommendations
            ],
            rules_executed=report.validation_metadata.rules_executed,
            rules_passed=report.validation_metadata.rules_passed,
            rules_failed=report.validation_metadata.rules_failed,
        )

    @staticmethod
    def _consistency_notes(
        plan: VisualizationPlan,
        trace: SearchTrace,
        selected_entry: SearchTraceEntry | None,
    ) -> list[str]:
        notes: list[str] = []
        if not trace.entries:
            notes.append("SearchTrace contains no explored states")
        if trace.selected_state_id is None:
            notes.append("SearchTrace does not identify a selected state")
        elif trace.selected_state_id != plan.planner_metadata.selected_state_id:
            notes.append("Plan and SearchTrace selected-state identifiers differ")
        if trace.entries and selected_entry is None:
            notes.append("Selected search state is absent from SearchTrace entries")
        if (
            selected_entry is not None
            and selected_entry.selected_chart != plan.recommended_chart
        ):
            notes.append("Selected search state chart differs from VisualizationPlan")
        if plan.planner_metadata.explored_states != len(trace.entries):
            notes.append("Plan explored-state count differs from SearchTrace")
        return notes

    @staticmethod
    def _category_for_action(action: str) -> DecisionCategory:
        if action.startswith("assign_"):
            return DecisionCategory.ENCODING
        if action.startswith("apply_aggregations:"):
            return DecisionCategory.AGGREGATION
        if action.startswith("apply_sorting:"):
            return DecisionCategory.SORTING
        if action.startswith("apply_filters:"):
            return DecisionCategory.FILTERING
        return DecisionCategory.SEARCH

    @staticmethod
    def _append_step(
        steps: list[DecisionStep],
        category: DecisionCategory,
        statement: str,
        evidence: list[str],
        state_id: str | None = None,
    ) -> None:
        steps.append(
            DecisionStep(
                sequence=len(steps) + 1,
                category=category,
                statement=statement,
                evidence=evidence,
                state_id=state_id,
            )
        )

    @staticmethod
    def _deduplicate(values: list[str]) -> list[str]:
        return list(dict.fromkeys(value for value in values if value))
