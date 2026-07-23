"""Structured persistence and serialization errors."""


class PersistenceError(Exception):
    """Base failure at the persistence boundary."""

    code = "persistence_error"


class StorageError(PersistenceError):
    code = "storage_error"


class RecordNotFoundError(PersistenceError):
    code = "record_not_found"


class RecordAlreadyExistsError(PersistenceError):
    code = "record_already_exists"


class SerializationError(PersistenceError):
    code = "serialization_error"


class UnsupportedSchemaVersionError(SerializationError):
    code = "unsupported_schema_version"


class MigrationError(SerializationError):
    code = "migration_error"


class SecretPersistenceError(PersistenceError):
    code = "secret_persistence_error"
