"""Instance-scoped visualization registry with installed-package discovery."""

from importlib.metadata import entry_points

from app.visualizations.base import VisualizationPlugin

ENTRY_POINT_GROUP = "vizmind.visualizations"


class VisualizationRegistryError(ValueError):
    pass


class VisualizationRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, VisualizationPlugin] = {}

    def register(self, plugin: VisualizationPlugin) -> None:
        identifier = plugin.metadata.visualization_id
        if identifier in self._plugins:
            raise VisualizationRegistryError(
                f"Visualization '{identifier}' is already registered"
            )
        self._plugins[identifier] = plugin

    def resolve(self, visualization_id: str) -> VisualizationPlugin:
        try:
            return self._plugins[visualization_id]
        except KeyError as error:
            raise VisualizationRegistryError(
                f"Visualization '{visualization_id}' is not registered"
            ) from error

    def installed(self) -> tuple[VisualizationPlugin, ...]:
        return tuple(self._plugins[key] for key in sorted(self._plugins))

    def discover(self) -> None:
        for entry_point in sorted(
            entry_points(group=ENTRY_POINT_GROUP), key=lambda item: item.name
        ):
            loaded = entry_point.load()
            plugin = loaded() if isinstance(loaded, type) else loaded
            if not isinstance(plugin, VisualizationPlugin):
                raise VisualizationRegistryError(
                    f"Entry point '{entry_point.name}' is not a VisualizationPlugin"
                )
            self.register(plugin)
