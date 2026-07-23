"""Public Plugin SDK and extension framework."""

from app.plugins.interfaces import (
    ConnectorPlugin,
    ExplanationProvider,
    ExplanationProviderPlugin,
    LifecycleHooks,
    PluginExtension,
    RendererPlugin,
    ValidatorPlugin,
    WorkflowStagePlugin,
)
from app.plugins.loader import ENTRY_POINT_GROUP, PluginLoader
from app.plugins.manager import PluginManager
from app.plugins.manifest import PluginManifest, PluginType
from app.plugins.models import InstalledPlugin, PluginState
from app.plugins.registry import PluginRegistry
from app.plugins.sandbox import PluginSandbox, PluginSandboxContext
from app.plugins.validation import (
    PluginInterfaceCatalog,
    PluginValidator,
    build_interface_catalog,
)

__all__ = [
    "ENTRY_POINT_GROUP",
    "ConnectorPlugin",
    "ExplanationProvider",
    "ExplanationProviderPlugin",
    "InstalledPlugin",
    "LifecycleHooks",
    "PluginExtension",
    "PluginInterfaceCatalog",
    "PluginLoader",
    "PluginManager",
    "PluginManifest",
    "PluginRegistry",
    "PluginSandbox",
    "PluginSandboxContext",
    "PluginState",
    "PluginType",
    "PluginValidator",
    "RendererPlugin",
    "ValidatorPlugin",
    "WorkflowStagePlugin",
    "build_interface_catalog",
]
