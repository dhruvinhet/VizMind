"""Sprint 13 Plugin SDK loading, validation, registry, and lifecycle tests."""

from collections.abc import Mapping
from importlib import metadata
from typing import Any

import pytest
from pydantic import ValidationError

from app.connectors.base import DataConnector
from app.connectors.models import ConnectionConfiguration
from app.plugins import (
    ConnectorPlugin,
    LifecycleHooks,
    PluginExtension,
    PluginInterfaceCatalog,
    PluginLoader,
    PluginManager,
    PluginManifest,
    PluginRegistry,
    PluginSandbox,
    PluginSandboxContext,
    PluginState,
    PluginType,
    PluginValidator,
    RendererPlugin,
    build_interface_catalog,
)
from app.plugins.exceptions import (
    DuplicateExtensionError,
    DuplicatePluginError,
    PluginCompatibilityError,
    PluginInterfaceError,
    PluginLifecycleError,
    PluginLoadError,
    PluginNotFoundError,
)
from app.plugins.interfaces import (
    ConnectorFactory,
    ExtensionFactory,
    RendererFactory,
)
from app.rendering.adapter import RendererAdapter

SAMPLE_ENTRY_POINT = "tests.test_plugins:SampleConnectorPlugin"


def _connector_factory(
    configuration: ConnectionConfiguration,
) -> DataConnector[Any]:
    del configuration
    raise NotImplementedError


def _renderer_factory() -> RendererAdapter:
    raise NotImplementedError


def _manifest(
    *,
    plugin_id: str = "sample.connector",
    plugin_type: str = PluginType.CONNECTOR,
    capabilities: tuple[str, ...] = ("sample_csv",),
    entry_point: str = SAMPLE_ENTRY_POINT,
    minimum: str = "1.0.0",
    maximum: str | None = "2.0.0",
) -> PluginManifest:
    return PluginManifest(
        plugin_id=plugin_id,
        name="Sample Plugin",
        version="1.2.0",
        author="VizMind Tests",
        description="A deterministic test plugin.",
        license="MIT",
        plugin_type=plugin_type,
        entry_point=entry_point,
        minimum_framework_version=minimum,
        maximum_framework_version=maximum,
        capabilities=capabilities,
    )


class SampleConnectorPlugin(ConnectorPlugin, LifecycleHooks):
    def __init__(self) -> None:
        self.events: list[str] = []

    @property
    def manifest(self) -> PluginManifest:
        return _manifest()

    def connectors(self) -> Mapping[str, ConnectorFactory]:
        return {"sample_csv": _connector_factory}

    def on_load(self, context: PluginSandboxContext) -> None:
        self.events.append(f"load:{context.framework_version}")

    def on_unload(self, context: PluginSandboxContext) -> None:
        self.events.append(f"unload:{context.plugin_id}")


class DynamicConnectorPlugin(ConnectorPlugin):
    def __init__(self, manifest: PluginManifest, capability: str) -> None:
        self._manifest = manifest
        self._capability = capability

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def connectors(self) -> Mapping[str, ConnectorFactory]:
        return {self._capability: _connector_factory}


class WrongInterfacePlugin(RendererPlugin):
    @property
    def manifest(self) -> PluginManifest:
        return _manifest(plugin_type=PluginType.CONNECTOR)

    def renderers(self) -> Mapping[str, RendererFactory]:
        return {"sample_csv": _renderer_factory}


class CapabilityMismatchPlugin(ConnectorPlugin):
    @property
    def manifest(self) -> PluginManifest:
        return _manifest()

    def connectors(self) -> Mapping[str, ConnectorFactory]:
        return {"different_capability": _connector_factory}


class CustomPlugin(PluginExtension):
    @property
    def manifest(self) -> PluginManifest:
        return _manifest(
            plugin_id="sample.custom",
            plugin_type="custom_extension",
            capabilities=("custom_capability",),
            entry_point="tests.test_plugins:CustomPlugin",
        )

    def customs(self) -> Mapping[str, ExtensionFactory]:
        return {"custom_capability": object}


def _manager(
    points: tuple[metadata.EntryPoint, ...] = (),
    *,
    framework_version: str = "1.5.0",
    catalog: PluginInterfaceCatalog | None = None,
) -> tuple[PluginManager, PluginRegistry]:
    validator = PluginValidator(framework_version, catalog)
    loader = PluginLoader(validator, entry_points_provider=lambda: points)
    registry = PluginRegistry(validator)
    manager = PluginManager(
        loader,
        registry,
        validator,
        PluginSandbox(framework_version),
    )
    return manager, registry


def test_manifest_is_immutable_and_validates_completeness() -> None:
    manifest = _manifest()

    assert manifest.plugin_id == "sample.connector"
    attribute = "name"
    with pytest.raises(ValidationError):
        setattr(manifest, attribute, "Changed")
    with pytest.raises(ValidationError):
        _manifest(capabilities=("z_capability", "a_capability"))
    with pytest.raises(ValidationError):
        _manifest(minimum="2.0.0", maximum="1.0.0")


def test_catalog_contains_all_supported_plugin_types() -> None:
    assert build_interface_catalog().plugin_types == tuple(sorted(PluginType.BUILT_INS))


def test_loader_loads_only_declared_installed_entry_point() -> None:
    point = metadata.EntryPoint(
        name="sample.connector",
        value=SAMPLE_ENTRY_POINT,
        group="vizmind.plugins",
    )
    manager, _ = _manager((point,))

    installed = manager.install("sample.connector")

    assert isinstance(installed.instance, SampleConnectorPlugin)
    assert installed.state is PluginState.INSTALLED
    assert manager.installed_plugins[0].capabilities == ("sample_csv",)


def test_loader_rejects_entry_point_manifest_mismatch() -> None:
    point = metadata.EntryPoint(
        name="different.name",
        value=SAMPLE_ENTRY_POINT,
        group="vizmind.plugins",
    )
    manager, _ = _manager((point,))

    with pytest.raises(PluginLoadError):
        manager.install("different.name")


def test_loader_rejects_non_plugin_entry_points() -> None:
    point = metadata.EntryPoint(
        name="not-a-plugin",
        value="builtins:object",
        group="vizmind.plugins",
    )
    manager, _ = _manager((point,))

    with pytest.raises(PluginInterfaceError):
        manager.install("not-a-plugin")


def test_loader_detects_duplicate_installed_entry_points() -> None:
    points = (
        metadata.EntryPoint(
            name="sample.connector", value=SAMPLE_ENTRY_POINT, group="vizmind.plugins"
        ),
        metadata.EntryPoint(
            name="sample.connector", value=SAMPLE_ENTRY_POINT, group="vizmind.plugins"
        ),
    )
    manager, _ = _manager(points)

    with pytest.raises(DuplicatePluginError):
        manager.install("sample.connector")


def test_registry_prevents_duplicate_plugin_ids() -> None:
    manager, _ = _manager()
    manager.install_instance(SampleConnectorPlugin())

    with pytest.raises(DuplicatePluginError):
        manager.install_instance(SampleConnectorPlugin())


def test_version_compatibility_is_enforced() -> None:
    plugin = DynamicConnectorPlugin(
        _manifest(
            plugin_id="future.connector",
            entry_point="tests.test_plugins:DynamicConnectorPlugin",
            minimum="2.0.0",
            maximum=None,
        ),
        "sample_csv",
    )
    manager, _ = _manager(framework_version="1.5.0")

    with pytest.raises(PluginCompatibilityError):
        manager.install_instance(plugin)


def test_declared_interface_and_capabilities_are_enforced() -> None:
    manager, _ = _manager()
    with pytest.raises(PluginInterfaceError):
        manager.install_instance(WrongInterfacePlugin())
    with pytest.raises(PluginInterfaceError):
        manager.install_instance(CapabilityMismatchPlugin())


def test_lifecycle_transitions_and_sandbox_hooks_are_deterministic() -> None:
    manager, registry = _manager()
    plugin = SampleConnectorPlugin()
    manager.install_instance(plugin)

    with pytest.raises(PluginLifecycleError):
        manager.enable("sample.connector")
    assert manager.load("sample.connector").state is PluginState.LOADED
    assert manager.enable("sample.connector").state is PluginState.ENABLED
    assert (
        registry.resolve_extension(PluginType.CONNECTOR, "sample_csv")
        is _connector_factory
    )
    assert manager.disable("sample.connector").state is PluginState.DISABLED
    with pytest.raises(PluginNotFoundError):
        registry.resolve_extension(PluginType.CONNECTOR, "sample_csv")
    assert manager.unload("sample.connector").state is PluginState.UNLOADED
    removed = manager.uninstall("sample.connector")

    assert removed.state is PluginState.UNLOADED
    assert plugin.events == ["load:1.5.0", "unload:sample.connector"]
    assert manager.installed_plugins == ()


def test_enabled_plugin_must_be_disabled_before_unload_or_uninstall() -> None:
    manager, _ = _manager()
    manager.install_instance(SampleConnectorPlugin())
    manager.load("sample.connector")
    manager.enable("sample.connector")

    with pytest.raises(PluginLifecycleError):
        manager.unload("sample.connector")
    with pytest.raises(PluginLifecycleError):
        manager.uninstall("sample.connector")


def test_duplicate_enabled_capabilities_are_rejected() -> None:
    manager, _ = _manager()
    first = DynamicConnectorPlugin(
        _manifest(
            plugin_id="first.connector",
            entry_point="tests.test_plugins:DynamicConnectorPlugin",
        ),
        "sample_csv",
    )
    second = DynamicConnectorPlugin(
        _manifest(
            plugin_id="second.connector",
            entry_point="tests.test_plugins:DynamicConnectorPlugin",
        ),
        "sample_csv",
    )
    for plugin in (first, second):
        manager.install_instance(plugin)
        manager.load(plugin.manifest.plugin_id)
    manager.enable("first.connector")

    with pytest.raises(DuplicateExtensionError):
        manager.enable("second.connector")
    assert manager.state("second.connector") is PluginState.LOADED


def test_future_plugin_category_uses_catalog_without_registry_redesign() -> None:
    catalog = build_interface_catalog()
    catalog.register_type("custom_extension", CustomPlugin, "customs")
    manager, registry = _manager(catalog=catalog)

    manager.install_instance(CustomPlugin())
    manager.load("sample.custom")
    manager.enable("sample.custom")

    assert registry.resolve_extension("custom_extension", "custom_capability") is object
