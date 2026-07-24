"""Trusted-plugin API boundary; this module is not a security sandbox."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import cast

from app.plugins.exceptions import PluginExecutionError, PluginInterfaceError
from app.plugins.interfaces import ExtensionFactory, LifecycleHooks, PluginExtension
from app.plugins.validation import InterfaceRequirement


@dataclass(frozen=True, slots=True)
class PluginSandboxContext:
    """Minimal public information exposed to optional lifecycle hooks."""

    framework_version: str
    plugin_id: str
    plugin_type: str
    capabilities: tuple[str, ...]


class PluginSandbox:
    """Invoke declared methods of administrator-trusted in-process plugins.

    This boundary constrains framework inputs, but cannot restrict filesystem,
    process, environment, memory, or network access. Untrusted plugins require
    an out-of-process worker/container boundary.
    """

    def __init__(self, framework_version: str) -> None:
        self.framework_version = framework_version

    def collect_contributions(
        self, plugin: PluginExtension, requirement: InterfaceRequirement
    ) -> MappingProxyType[str, ExtensionFactory]:
        method = getattr(plugin, requirement.contribution_method, None)
        if method is None or not callable(method):
            raise PluginInterfaceError(
                f"Plugin '{plugin.manifest.plugin_id}' has no declared "
                "contribution method"
            )
        try:
            contributions: object = method()
        except Exception as error:
            raise PluginExecutionError(
                f"Plugin '{plugin.manifest.plugin_id}' contribution discovery failed"
            ) from error
        if not isinstance(contributions, Mapping):
            raise PluginInterfaceError("Plugin contributions must be a mapping")
        normalized = {str(key): value for key, value in contributions.items()}
        expected = set(plugin.manifest.capabilities)
        if set(normalized) != expected:
            raise PluginInterfaceError(
                f"Plugin '{plugin.manifest.plugin_id}' capabilities do not match "
                "its contributions"
            )
        if any(not callable(value) for value in normalized.values()):
            raise PluginInterfaceError("Every plugin contribution must be a factory")
        factories = cast(dict[str, ExtensionFactory], dict(sorted(normalized.items())))
        return MappingProxyType(factories)

    def load(self, plugin: PluginExtension) -> None:
        if isinstance(plugin, LifecycleHooks):
            self._invoke(plugin, "on_load")

    def unload(self, plugin: PluginExtension) -> None:
        if isinstance(plugin, LifecycleHooks):
            self._invoke(plugin, "on_unload")

    def _invoke(self, plugin: LifecycleHooks, operation: str) -> None:
        manifest = cast(PluginExtension, plugin).manifest
        context = PluginSandboxContext(
            framework_version=self.framework_version,
            plugin_id=manifest.plugin_id,
            plugin_type=manifest.plugin_type,
            capabilities=manifest.capabilities,
        )
        try:
            getattr(plugin, operation)(context)
        except Exception as error:
            raise PluginExecutionError(
                f"Plugin '{manifest.plugin_id}' {operation} failed"
            ) from error
