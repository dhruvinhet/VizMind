"""Deterministic plugin lifecycle transition policy."""

from app.plugins.exceptions import PluginLifecycleError
from app.plugins.models import PluginState


class LifecycleTransitions:
    """Validate explicit state transitions without hidden shortcuts."""

    _ALLOWED = {
        "load": {
            PluginState.INSTALLED: PluginState.LOADED,
            PluginState.UNLOADED: PluginState.LOADED,
        },
        "enable": {
            PluginState.LOADED: PluginState.ENABLED,
            PluginState.DISABLED: PluginState.ENABLED,
        },
        "disable": {PluginState.ENABLED: PluginState.DISABLED},
        "unload": {
            PluginState.LOADED: PluginState.UNLOADED,
            PluginState.DISABLED: PluginState.UNLOADED,
        },
    }

    @classmethod
    def transition(cls, operation: str, current: PluginState) -> PluginState:
        target = cls._ALLOWED.get(operation, {}).get(current)
        if target is None:
            raise PluginLifecycleError(
                f"Cannot {operation} a plugin in '{current.value}' state"
            )
        return target

    @staticmethod
    def ensure_uninstallable(current: PluginState) -> None:
        if current not in {PluginState.INSTALLED, PluginState.UNLOADED}:
            raise PluginLifecycleError(
                f"Cannot uninstall a plugin in '{current.value}' state"
            )
