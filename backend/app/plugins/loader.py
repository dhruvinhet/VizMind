"""Installed Python package entry-point discovery and loading."""

import inspect
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from importlib import metadata
from typing import Protocol, cast

from app.plugins.exceptions import (
    DuplicatePluginError,
    PluginInterfaceError,
    PluginLoadError,
    PluginNotFoundError,
)
from app.plugins.interfaces import PluginExtension
from app.plugins.validation import PluginValidator

ENTRY_POINT_GROUP = "vizmind.plugins"


class EntryPoint(Protocol):
    name: str
    value: str
    group: str

    def load(self) -> object: ...


EntryPointProvider = Callable[[], Iterable[EntryPoint]]


@dataclass(frozen=True, slots=True)
class LoadedPlugin:
    entry_point_name: str
    instance: PluginExtension


def installed_entry_points() -> Iterable[EntryPoint]:
    return cast(
        Iterable[EntryPoint], metadata.entry_points().select(group=ENTRY_POINT_GROUP)
    )


class PluginLoader:
    """Load only explicit VizMind entry points from installed distributions."""

    def __init__(
        self,
        validator: PluginValidator,
        *,
        entry_points_provider: EntryPointProvider = installed_entry_points,
    ) -> None:
        self._validator = validator
        self._entry_points_provider = entry_points_provider

    def discover(self) -> tuple[EntryPoint, ...]:
        points = tuple(
            sorted(
                (
                    point
                    for point in self._entry_points_provider()
                    if point.group == ENTRY_POINT_GROUP
                ),
                key=lambda point: (point.name, point.value),
            )
        )
        names = tuple(point.name for point in points)
        duplicates = tuple(sorted({name for name in names if names.count(name) > 1}))
        if duplicates:
            raise DuplicatePluginError(
                f"Duplicate installed plugin entry points: {', '.join(duplicates)}"
            )
        return points

    def load(self, plugin_id: str) -> LoadedPlugin:
        point = next((item for item in self.discover() if item.name == plugin_id), None)
        if point is None:
            raise PluginNotFoundError(
                f"Installed plugin entry point '{plugin_id}' was not found"
            )
        try:
            loaded = point.load()
        except Exception as error:
            raise PluginLoadError(
                f"Plugin entry point '{plugin_id}' could not be imported"
            ) from error
        instance: object
        if inspect.isclass(loaded):
            if not issubclass(loaded, PluginExtension):
                raise PluginInterfaceError(
                    f"Entry point '{plugin_id}' is not a PluginExtension class"
                )
            try:
                instance = loaded()
            except Exception as error:
                raise PluginLoadError(
                    f"Plugin entry point '{plugin_id}' could not be instantiated"
                ) from error
        else:
            instance = loaded
        if not isinstance(instance, PluginExtension):
            raise PluginInterfaceError(
                f"Entry point '{plugin_id}' did not provide a PluginExtension"
            )
        manifest = instance.manifest
        if manifest.plugin_id != point.name:
            raise PluginLoadError("Entry point name must match manifest plugin_id")
        if manifest.entry_point != point.value:
            raise PluginLoadError(
                "Manifest entry_point does not match package metadata"
            )
        self._validator.validate_manifest(manifest)
        self._validator.validate_interface(instance)
        return LoadedPlugin(entry_point_name=point.name, instance=instance)
