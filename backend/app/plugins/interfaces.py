"""Public SDK interfaces for every supported extension category."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, Protocol

from app.connectors.base import DataConnector
from app.connectors.models import ConnectionConfiguration
from app.constraints.report import ValidationReport
from app.constraints.rules import ValidationRule
from app.explanations.models import Explanation
from app.models.intent import IntentTensor
from app.orchestrator.stages import WorkflowStage
from app.planning.plan import VisualizationPlan
from app.planning.trace import SearchTrace
from app.plugins.manifest import PluginManifest
from app.rendering.adapter import RendererAdapter

if TYPE_CHECKING:
    from app.plugins.sandbox import PluginSandboxContext

type ExtensionFactory = Callable[..., object]


class ConnectorFactory(Protocol):
    def __call__(
        self, configuration: ConnectionConfiguration
    ) -> DataConnector[Any]: ...


class RendererFactory(Protocol):
    def __call__(self) -> RendererAdapter: ...


class WorkflowStageFactory(Protocol):
    def __call__(self) -> WorkflowStage: ...


class ValidatorFactory(Protocol):
    def __call__(self) -> ValidationRule: ...


class ExplanationProvider(ABC):
    """Public explanation provider contract mirroring existing symbolic inputs."""

    @abstractmethod
    def explain(
        self,
        intent: IntentTensor,
        plan: VisualizationPlan,
        trace: SearchTrace,
        validation: ValidationReport,
    ) -> Explanation:
        """Produce an explanation without mutating any input."""


class ExplanationProviderFactory(Protocol):
    def __call__(self) -> ExplanationProvider: ...


class PluginExtension(ABC):
    """Base identity contract implemented by all installed plugins."""

    @property
    @abstractmethod
    def manifest(self) -> PluginManifest:
        """Return this plugin's immutable manifest."""


class LifecycleHooks(ABC):
    """Optional lifecycle callbacks receiving only the public sandbox context."""

    @abstractmethod
    def on_load(self, context: "PluginSandboxContext") -> None:
        """Prepare resources without accessing framework internals."""

    @abstractmethod
    def on_unload(self, context: "PluginSandboxContext") -> None:
        """Release resources owned by this plugin."""


class ConnectorPlugin(PluginExtension):
    @abstractmethod
    def connectors(self) -> Mapping[str, ConnectorFactory]:
        """Return declared connector factories by capability name."""


class RendererPlugin(PluginExtension):
    @abstractmethod
    def renderers(self) -> Mapping[str, RendererFactory]:
        """Return declared renderer factories by capability name."""


class WorkflowStagePlugin(PluginExtension):
    @abstractmethod
    def workflow_stages(self) -> Mapping[str, WorkflowStageFactory]:
        """Return declared immutable workflow-stage factories."""


class ValidatorPlugin(PluginExtension):
    @abstractmethod
    def validators(self) -> Mapping[str, ValidatorFactory]:
        """Return declared validation-rule factories."""


class ExplanationProviderPlugin(PluginExtension):
    @abstractmethod
    def explanation_providers(
        self,
    ) -> Mapping[str, ExplanationProviderFactory]:
        """Return declared explanation-provider factories."""
