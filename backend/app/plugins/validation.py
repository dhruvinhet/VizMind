"""Manifest compatibility, interface, and capability validation."""

from dataclasses import dataclass

from packaging.version import InvalidVersion, Version

from app.plugins.exceptions import (
    ManifestValidationError,
    PluginCompatibilityError,
    PluginInterfaceError,
)
from app.plugins.interfaces import (
    ConnectorPlugin,
    ExplanationProviderPlugin,
    PluginExtension,
    RendererPlugin,
    ValidatorPlugin,
    WorkflowStagePlugin,
)
from app.plugins.manifest import PluginManifest, PluginType


@dataclass(frozen=True, slots=True)
class InterfaceRequirement:
    interface: type[object]
    contribution_method: str


class PluginInterfaceCatalog:
    """Extensible mapping from category strings to SDK interfaces."""

    def __init__(self) -> None:
        self._requirements: dict[str, InterfaceRequirement] = {}

    def register_type(
        self,
        plugin_type: str,
        interface: type[object],
        contribution_method: str,
    ) -> None:
        if plugin_type in self._requirements:
            raise ValueError(f"Plugin type '{plugin_type}' is already registered")
        self._requirements[plugin_type] = InterfaceRequirement(
            interface=interface, contribution_method=contribution_method
        )

    def resolve(self, plugin_type: str) -> InterfaceRequirement:
        try:
            return self._requirements[plugin_type]
        except KeyError as error:
            raise ManifestValidationError(
                f"Unsupported plugin type '{plugin_type}'"
            ) from error

    @property
    def plugin_types(self) -> tuple[str, ...]:
        return tuple(sorted(self._requirements))

    @property
    def requirements(self) -> tuple[tuple[str, InterfaceRequirement], ...]:
        return tuple(
            (name, self._requirements[name]) for name in sorted(self._requirements)
        )


def build_interface_catalog() -> PluginInterfaceCatalog:
    catalog = PluginInterfaceCatalog()
    catalog.register_type(PluginType.CONNECTOR, ConnectorPlugin, "connectors")
    catalog.register_type(PluginType.RENDERER, RendererPlugin, "renderers")
    catalog.register_type(
        PluginType.WORKFLOW_STAGE, WorkflowStagePlugin, "workflow_stages"
    )
    catalog.register_type(PluginType.VALIDATOR, ValidatorPlugin, "validators")
    catalog.register_type(
        PluginType.EXPLANATION_PROVIDER,
        ExplanationProviderPlugin,
        "explanation_providers",
    )
    return catalog


class PluginValidator:
    """Validate installed plugins against framework and interface contracts."""

    def __init__(
        self,
        framework_version: str,
        catalog: PluginInterfaceCatalog | None = None,
    ) -> None:
        try:
            self.framework_version = Version(framework_version)
        except InvalidVersion as error:
            raise ValueError("framework_version is invalid") from error
        self.catalog = catalog or build_interface_catalog()

    def validate_manifest(self, manifest: PluginManifest) -> None:
        self.catalog.resolve(manifest.plugin_type)
        current = self.framework_version
        minimum = Version(manifest.minimum_framework_version)
        maximum = (
            Version(manifest.maximum_framework_version)
            if manifest.maximum_framework_version
            else None
        )
        if current < minimum or (maximum is not None and current > maximum):
            raise PluginCompatibilityError(
                f"Plugin '{manifest.plugin_id}' is incompatible with framework "
                f"{current}"
            )

    def validate_interface(self, plugin: PluginExtension) -> InterfaceRequirement:
        manifest = plugin.manifest
        requirement = self.catalog.resolve(manifest.plugin_type)
        if not isinstance(plugin, requirement.interface):
            raise PluginInterfaceError(
                f"Plugin '{manifest.plugin_id}' must implement "
                f"{requirement.interface.__name__}"
            )
        other_interfaces = tuple(
            item.interface
            for name, item in self.catalog.requirements
            if name != manifest.plugin_type and isinstance(plugin, item.interface)
        )
        if other_interfaces:
            raise PluginInterfaceError(
                f"Plugin '{manifest.plugin_id}' implements undeclared interfaces"
            )
        return requirement
