"""Deterministic versioned persistence serialization and migrations."""

import json
from collections.abc import Callable, Mapping
from typing import Any, cast

from pydantic import BaseModel, JsonValue, ValidationError

from app.orchestrator.context import WorkflowContext
from app.persistence.exceptions import (
    MigrationError,
    SerializationError,
    UnsupportedSchemaVersionError,
)

type Payload = dict[str, JsonValue]
type Migration = Callable[[Payload], Payload]


class VersionedSerializer:
    """Canonical JSON envelopes with explicit sequential migration hooks."""

    def __init__(self, current_version: int = 1) -> None:
        if current_version < 1:
            raise ValueError("current_version must be positive")
        self.current_version = current_version
        self._migrations: dict[int, Migration] = {}

    def register_migration(self, from_version: int, migration: Migration) -> None:
        if from_version < 0 or from_version >= self.current_version:
            raise ValueError("Migration source version is outside the supported range")
        if from_version in self._migrations:
            raise ValueError(f"Migration from version {from_version} already exists")
        self._migrations[from_version] = migration

    def dumps(self, kind: str, payload: Mapping[str, JsonValue]) -> str:
        envelope = {
            "kind": kind,
            "payload": dict(payload),
            "schema_version": self.current_version,
        }
        try:
            return json.dumps(
                envelope,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
                allow_nan=False,
            )
        except (TypeError, ValueError) as error:
            raise SerializationError("Payload is not canonical JSON") from error

    def loads(self, serialized: str, *, expected_kind: str) -> Payload:
        try:
            raw: object = json.loads(serialized)
        except (json.JSONDecodeError, TypeError) as error:
            raise SerializationError("Persisted payload is not valid JSON") from error
        if not isinstance(raw, dict):
            raise SerializationError("Persisted envelope must be an object")
        envelope = cast(dict[str, Any], raw)
        version = envelope.get("schema_version", 0)
        if not isinstance(version, int) or version < 0:
            raise SerializationError("Persisted schema_version is invalid")
        if version > self.current_version:
            raise UnsupportedSchemaVersionError(
                f"Schema version {version} is newer than {self.current_version}"
            )
        migrated = cast(Payload, envelope)
        while version < self.current_version:
            migration = self._migrations.get(version)
            if migration is None:
                raise MigrationError(f"No migration registered from version {version}")
            try:
                migrated = migration(migrated)
            except Exception as error:
                raise MigrationError(
                    f"Migration from version {version} failed"
                ) from error
            next_version = migrated.get("schema_version")
            if not isinstance(next_version, int) or next_version <= version:
                raise MigrationError("Migration did not advance schema_version")
            version = next_version
        if migrated.get("kind") != expected_kind:
            raise SerializationError(
                f"Expected payload kind '{expected_kind}', got '{migrated.get('kind')}'"
            )
        payload = migrated.get("payload")
        if not isinstance(payload, dict):
            raise SerializationError("Persisted payload field must be an object")
        return payload


def model_payload(model: BaseModel) -> Payload:
    """Return one Pydantic model as JSON-native persistence data."""
    return model.model_dump(mode="json")


def workflow_payload(context: WorkflowContext) -> Payload:
    """Serialize a workflow while explicitly excluding internal events."""
    return cast(Payload, context.model_dump(mode="json", exclude={"events"}))


def restore_workflow(payload: Mapping[str, JsonValue]) -> WorkflowContext:
    """Rehydrate the frozen WorkflowContext from persisted JSON."""
    try:
        return WorkflowContext.model_validate(payload)
    except ValidationError as error:
        raise SerializationError("Persisted workflow is incompatible") from error
