"""Factory registry for renderer adapters."""

from collections.abc import Callable

from app.rendering.adapter import RendererAdapter, RendererName, VegaLiteAdapter
from app.rendering.exceptions import RendererIssue, RendererRegistryError

RendererFactory = Callable[[], RendererAdapter]


class RendererRegistry:
    """Resolve renderer adapters through registered factories without conditionals."""

    def __init__(self) -> None:
        """Initialize an empty renderer registry."""
        self._factories: dict[RendererName, RendererFactory] = {}

    def register(
        self,
        name: RendererName,
        factory: RendererFactory,
        *,
        replace: bool = False,
    ) -> None:
        """Register one renderer factory under a stable name."""
        if name in self._factories and not replace:
            raise RendererRegistryError(
                [
                    RendererIssue(
                        code="duplicate_renderer",
                        message=f"Renderer '{name.value}' is already registered",
                        affected_fields=["renderer"],
                    )
                ]
            )
        self._factories[name] = factory

    def create(self, name: RendererName) -> RendererAdapter:
        """Create the selected adapter or return a structured registry error."""
        try:
            factory = self._factories[name]
        except KeyError as error:
            raise RendererRegistryError(
                [
                    RendererIssue(
                        code="renderer_not_registered",
                        message=f"Renderer '{name.value}' is not registered",
                        affected_fields=["renderer"],
                    )
                ]
            ) from error
        return factory()

    @property
    def registered_names(self) -> frozenset[RendererName]:
        """Return the immutable set of registered renderer names."""
        return frozenset(self._factories)


def build_renderer_registry() -> RendererRegistry:
    """Build the default registry with the Sprint 6 Vega-Lite adapter."""
    registry = RendererRegistry()
    registry.register(RendererName.VEGA_LITE, VegaLiteAdapter)
    return registry
