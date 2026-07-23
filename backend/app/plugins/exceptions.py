"""Structured Plugin SDK failures."""


class PluginError(Exception):
    code = "plugin_error"


class ManifestValidationError(PluginError):
    code = "manifest_validation_error"


class PluginCompatibilityError(PluginError):
    code = "plugin_compatibility_error"


class PluginInterfaceError(PluginError):
    code = "plugin_interface_error"


class PluginNotFoundError(PluginError):
    code = "plugin_not_found"


class DuplicatePluginError(PluginError):
    code = "duplicate_plugin"


class DuplicateExtensionError(PluginError):
    code = "duplicate_extension"


class PluginLoadError(PluginError):
    code = "plugin_load_error"


class PluginLifecycleError(PluginError):
    code = "plugin_lifecycle_error"


class PluginExecutionError(PluginError):
    code = "plugin_execution_error"
