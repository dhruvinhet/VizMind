"""Plugin identity, state, and contribution registry."""

from dataclasses import replace
from types import MappingProxyType

from app.plugins.exceptions import (
    DuplicateExtensionError,
    DuplicatePluginError,
    PluginNotFoundError,
)
from app.plugins.interfaces import ExtensionFactory, PluginExtension
from app.plugins.models import InstalledPlugin, PluginRecord, PluginState
from app.plugins.validation import PluginValidator


class PluginRegistry:
    """Register compatible plugins and expose enabled extensions."""

    def __init__(self, validator: PluginValidator) -> None:
        self._validator = validator
        self._plugins: dict[str, PluginRecord] = {}
        self._extensions: dict[str, dict[str, tuple[str, ExtensionFactory]]] = {}

    def register(
        self,
        plugin: PluginExtension,
        contributions: MappingProxyType[str, ExtensionFactory],
    ) -> PluginRecord:
        manifest = plugin.manifest
        if manifest.plugin_id in self._plugins:
            raise DuplicatePluginError(
                f"Plugin '{manifest.plugin_id}' is already installed"
            )
        self._validator.validate_manifest(manifest)
        self._validator.validate_interface(plugin)
        record = PluginRecord(
            manifest=manifest,
            instance=plugin,
            state=PluginState.INSTALLED,
            contributions=contributions,
        )
        self._plugins[manifest.plugin_id] = record
        return record

    def resolve(self, plugin_id: str) -> PluginRecord:
        try:
            return self._plugins[plugin_id]
        except KeyError as error:
            raise PluginNotFoundError(
                f"Plugin '{plugin_id}' is not installed"
            ) from error

    def update_state(self, plugin_id: str, state: PluginState) -> PluginRecord:
        record = self.resolve(plugin_id)
        updated = replace(record, state=state)
        self._plugins[plugin_id] = updated
        return updated

    def activate(self, plugin_id: str) -> None:
        record = self.resolve(plugin_id)
        category = self._extensions.setdefault(record.manifest.plugin_type, {})
        duplicates = tuple(
            capability
            for capability in record.contributions
            if capability in category and category[capability][0] != plugin_id
        )
        if duplicates:
            raise DuplicateExtensionError(
                f"Extension capabilities already registered: {', '.join(duplicates)}"
            )
        for capability, contribution in record.contributions.items():
            category[capability] = (plugin_id, contribution)

    def deactivate(self, plugin_id: str) -> None:
        record = self.resolve(plugin_id)
        category = self._extensions.get(record.manifest.plugin_type, {})
        for capability in tuple(category):
            if category[capability][0] == plugin_id:
                del category[capability]

    def unregister(self, plugin_id: str) -> PluginRecord:
        record = self.resolve(plugin_id)
        self.deactivate(plugin_id)
        del self._plugins[plugin_id]
        return record

    def resolve_extension(self, plugin_type: str, capability: str) -> ExtensionFactory:
        try:
            return self._extensions[plugin_type][capability][1]
        except KeyError as error:
            raise PluginNotFoundError(
                f"Extension '{plugin_type}:{capability}' is not enabled"
            ) from error

    @property
    def installed_plugins(self) -> tuple[InstalledPlugin, ...]:
        return tuple(
            InstalledPlugin(
                plugin_id=record.manifest.plugin_id,
                name=record.manifest.name,
                version=record.manifest.version,
                plugin_type=record.manifest.plugin_type,
                state=record.state,
                capabilities=record.manifest.capabilities,
            )
            for record in sorted(
                self._plugins.values(), key=lambda item: item.manifest.plugin_id
            )
        )

    def extensions(self, plugin_type: str) -> MappingProxyType[str, ExtensionFactory]:
        category = self._extensions.get(plugin_type, {})
        return MappingProxyType({name: category[name][1] for name in sorted(category)})
