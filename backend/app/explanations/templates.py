"""Reusable deterministic explanation templates."""

from enum import StrEnum

from app.explanations.exceptions import ExplanationTemplateError


class TemplateKey(StrEnum):
    """Stable identifiers for reusable explanation text templates."""

    SUMMARY = "summary"
    INTENT_WITH_REASON = "intent_with_reason"
    INTENT_WITHOUT_REASON = "intent_without_reason"
    SEARCH = "search"
    SEARCH_EMPTY = "search_empty"
    CHART_WINNER = "chart_winner"
    CHART_NO_TRACE = "chart_no_trace"
    ALTERNATIVE_LOST = "alternative_lost"
    ALTERNATIVE_TIE = "alternative_tie"
    ENCODING = "encoding"
    ENCODING_NO_TRACE = "encoding_no_trace"
    VALIDATION_PASSED = "validation_passed"
    VALIDATION_FAILED = "validation_failed"
    ACTION = "action"
    STEP_LINE = "step_line"
    CANDIDATE_LINE = "candidate_line"
    ENCODING_LINE = "encoding_line"
    DEVELOPER_METADATA = "developer_metadata"


TEMPLATES: dict[TemplateKey, str] = {
    TemplateKey.SUMMARY: (
        "The '{task}' intent produced a '{chart}' plan with validation score "
        "{validation_score:.2f}."
    ),
    TemplateKey.INTENT_WITH_REASON: (
        "IntentTensor classified the request as '{task}' with confidence "
        "{confidence:.2f}; recorded rationale: {reasoning}"
    ),
    TemplateKey.INTENT_WITHOUT_REASON: (
        "IntentTensor classified the request as '{task}' with confidence "
        "{confidence:.2f}; no additional task rationale was recorded."
    ),
    TemplateKey.SEARCH: (
        "The planner explored {states} states across these chart candidates: "
        "{candidates}."
    ),
    TemplateKey.SEARCH_EMPTY: (
        "No explored search states were recorded, so planner-path evidence is "
        "unavailable."
    ),
    TemplateKey.CHART_WINNER: (
        "The planner selected '{chart}' with winning score {score:.2f}. {evidence}"
    ),
    TemplateKey.CHART_NO_TRACE: (
        "The plan recommends '{chart}', but the trace contains no matching "
        "selected state."
    ),
    TemplateKey.ALTERNATIVE_LOST: (
        "'{alternative}' was not selected because its best score "
        "{alternative_score:.2f} "
        "was below '{winner}' at {winner_score:.2f}."
    ),
    TemplateKey.ALTERNATIVE_TIE: (
        "'{alternative}' tied '{winner}' at {winner_score:.2f}; the deterministic "
        "search ordering selected '{winner}'."
    ),
    TemplateKey.ENCODING: (
        "{channel} uses '{field}' as a {role}. Trace evidence: {evidence}"
    ),
    TemplateKey.ENCODING_NO_TRACE: (
        "{channel} uses '{field}' as a {role}; no matching trace action was recorded."
    ),
    TemplateKey.VALIDATION_PASSED: (
        "Constraint validation passed {passed}/{executed} rules with score {score:.2f}."
    ),
    TemplateKey.VALIDATION_FAILED: (
        "Constraint validation failed {failed}/{executed} rules with score {score:.2f}."
    ),
    TemplateKey.ACTION: "Planner action: {action_reason}",
    TemplateKey.STEP_LINE: "{sequence}. [{category}] {statement}",
    TemplateKey.CANDIDATE_LINE: (
        "- {chart}: best_score={score:.2f}, states={states}, selected={selected}"
    ),
    TemplateKey.ENCODING_LINE: "- {channel}: {field} ({role}) — {reason}",
    TemplateKey.DEVELOPER_METADATA: (
        "winning_state={state_id}, trace_entries={trace_entries}, "
        "validation_rules={validation_rules}, inputs_consistent={consistent}"
    ),
}


class TemplateManager:
    """Render registered explanation templates with explicit evidence values."""

    def render(self, key: TemplateKey, **values: object) -> str:
        """Render a template or raise a meaningful template error."""
        try:
            template = TEMPLATES[key]
        except KeyError as error:
            raise ExplanationTemplateError(f"Unknown template '{key}'") from error
        return template.format(**values)
