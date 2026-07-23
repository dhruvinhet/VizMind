# Plugin SDK

Installed packages declare entry points in the `vizmind.plugins` group. The entry
point name must equal `PluginManifest.plugin_id`, and its value must equal the
manifest `entry_point`.

## Supported interfaces

- `ConnectorPlugin`
- `RendererPlugin`
- `WorkflowStagePlugin`
- `ValidatorPlugin`
- `ExplanationProviderPlugin`

Each plugin declares one category and returns capability factories through only
that category's method. Capabilities must exactly match the sorted manifest list.

## Lifecycle

```text
install -> load -> enable -> disable -> unload -> uninstall
```

Enabled plugins must be disabled before unloading. Optional lifecycle hooks receive
only `PluginSandboxContext`. The sandbox is an API boundary, not process isolation;
install only trusted packages.

The loader performs no downloads. It reads installed Python metadata, validates
version compatibility, and rejects duplicate IDs or capabilities.
