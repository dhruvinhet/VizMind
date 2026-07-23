"""Immutable runtime plugin descriptors and state."""

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from app.plugins.interfaces import ExtensionFactory, PluginExtension
from app.plugins.manifest import PluginManifest


class PluginState(StrEnum):
    INSTALLED = "installed"
    LOADED = "loaded"
    ENABLED = "enabled"
    DISABLED = "disabled"
    UNLOADED = "unloaded"


@dataclass(frozen=True, slots=True)
class PluginRecord:
    manifest: PluginManifest
    instance: PluginExtension
    state: PluginState
    contributions: MappingProxyType[str, ExtensionFactory]


@dataclass(frozen=True, slots=True)
class InstalledPlugin:
    plugin_id: str
    name: str
    version: str
    plugin_type: str
    state: PluginState
    capabilities: tuple[str, ...]
