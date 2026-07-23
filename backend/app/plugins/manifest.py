"""Immutable external plugin manifest schema."""

from typing import Annotated, Self

from packaging.version import InvalidVersion, Version
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
PluginIdentifier = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        pattern=r"^[a-z0-9](?:[a-z0-9._-]*[a-z0-9])?$",
    ),
]
EntryPointValue = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        pattern=r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*:[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*$",
    ),
]


class PluginType:
    """Built-in category names; the catalog can register future strings."""

    CONNECTOR = "connector"
    RENDERER = "renderer"
    WORKFLOW_STAGE = "workflow_stage"
    VALIDATOR = "validator"
    EXPLANATION_PROVIDER = "explanation_provider"

    BUILT_INS = (
        CONNECTOR,
        RENDERER,
        WORKFLOW_STAGE,
        VALIDATOR,
        EXPLANATION_PROVIDER,
    )


class PluginManifest(BaseModel):
    """Complete immutable declaration read from an installed entry point."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    plugin_id: PluginIdentifier
    name: NonEmptyString
    version: NonEmptyString
    author: NonEmptyString
    description: NonEmptyString
    license: NonEmptyString
    plugin_type: PluginIdentifier
    entry_point: EntryPointValue
    minimum_framework_version: NonEmptyString
    maximum_framework_version: NonEmptyString | None = None
    capabilities: tuple[PluginIdentifier, ...] = Field(min_length=1)

    @field_validator(
        "version", "minimum_framework_version", "maximum_framework_version"
    )
    @classmethod
    def validate_version(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            Version(value)
        except InvalidVersion as error:
            raise ValueError(f"'{value}' is not a valid version") from error
        return value

    @field_validator("capabilities")
    @classmethod
    def validate_capabilities(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("Plugin capabilities must be unique")
        if value != tuple(sorted(value)):
            raise ValueError("Plugin capabilities must be sorted")
        return value

    @model_validator(mode="after")
    def validate_version_range(self) -> Self:
        minimum = Version(self.minimum_framework_version)
        if (
            self.maximum_framework_version is not None
            and Version(self.maximum_framework_version) < minimum
        ):
            raise ValueError(
                "maximum_framework_version cannot precede minimum_framework_version"
            )
        return self
