"""High-level installation and lifecycle orchestration."""

from app.plugins.interfaces import PluginExtension
from app.plugins.lifecycle import LifecycleTransitions
from app.plugins.loader import PluginLoader
from app.plugins.models import InstalledPlugin, PluginRecord, PluginState
from app.plugins.registry import PluginRegistry
from app.plugins.sandbox import PluginSandbox
from app.plugins.validation import PluginValidator


class PluginManager:
    """Coordinate loader, validation, sandbox, registry, and lifecycle state."""

    def __init__(
        self,
        loader: PluginLoader,
        registry: PluginRegistry,
        validator: PluginValidator,
        sandbox: PluginSandbox,
    ) -> None:
        self._loader = loader
        self._registry = registry
        self._validator = validator
        self._sandbox = sandbox

    def install(self, plugin_id: str) -> PluginRecord:
        return self.install_instance(self._loader.load(plugin_id).instance)

    def install_instance(self, plugin: PluginExtension) -> PluginRecord:
        self._validator.validate_manifest(plugin.manifest)
        requirement = self._validator.validate_interface(plugin)
        contributions = self._sandbox.collect_contributions(plugin, requirement)
        return self._registry.register(plugin, contributions)

    def load(self, plugin_id: str) -> PluginRecord:
        record = self._registry.resolve(plugin_id)
        target = LifecycleTransitions.transition("load", record.state)
        self._sandbox.load(record.instance)
        return self._registry.update_state(plugin_id, target)

    def enable(self, plugin_id: str) -> PluginRecord:
        record = self._registry.resolve(plugin_id)
        target = LifecycleTransitions.transition("enable", record.state)
        self._registry.activate(plugin_id)
        return self._registry.update_state(plugin_id, target)

    def disable(self, plugin_id: str) -> PluginRecord:
        record = self._registry.resolve(plugin_id)
        target = LifecycleTransitions.transition("disable", record.state)
        self._registry.deactivate(plugin_id)
        return self._registry.update_state(plugin_id, target)

    def unload(self, plugin_id: str) -> PluginRecord:
        record = self._registry.resolve(plugin_id)
        target = LifecycleTransitions.transition("unload", record.state)
        self._sandbox.unload(record.instance)
        return self._registry.update_state(plugin_id, target)

    def uninstall(self, plugin_id: str) -> PluginRecord:
        record = self._registry.resolve(plugin_id)
        LifecycleTransitions.ensure_uninstallable(record.state)
        return self._registry.unregister(plugin_id)

    @property
    def installed_plugins(self) -> tuple[InstalledPlugin, ...]:
        return self._registry.installed_plugins

    def state(self, plugin_id: str) -> PluginState:
        return self._registry.resolve(plugin_id).state
