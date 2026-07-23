"""Public deterministic ExplanationEngine orchestration."""

from app.constraints.report import ValidationReport
from app.explanations.models import Explanation
from app.explanations.sections import ExplanationSections
from app.models.intent import IntentTensor
from app.planning.plan import VisualizationPlan
from app.planning.trace import SearchTrace


class ExplanationEngine:
    """Generate structured explanations from existing symbolic outputs."""

    def __init__(self, sections: ExplanationSections | None = None) -> None:
        """Initialize with deterministic section builders."""
        self._sections = sections or ExplanationSections()

    def explain(
        self,
        intent: IntentTensor,
        plan: VisualizationPlan,
        trace: SearchTrace,
        validation: ValidationReport,
    ) -> Explanation:
        """Return an explanation without rerunning or modifying prior stages."""
        return self._sections.build(intent, plan, trace, validation)
