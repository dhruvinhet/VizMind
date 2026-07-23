# Connector SDK

Connectors implement the public `DataConnector` lifecycle:

1. `validate()` checks configuration and prerequisites.
2. `connect()` opens a read-only source.
3. `load()` returns the canonical immutable Dataset.
4. `metadata()` returns secret-safe source details.
5. `disconnect()` releases resources idempotently.

Use frozen Pydantic connection models and register implementations with an
instance-scoped `ConnectorRegistry`. Connector factories resolve configuration
through `ConnectorFactory`; downstream workflow components remain source-neutral.

## Safety requirements

- Read-only access only.
- No arbitrary SQL, writes, joins, caches, or pools.
- Normalize rows without semantic cleaning.
- Never include passwords or tokens in metadata or exceptions.
- Translate vendor errors into structured connector errors.

Built-in connectors cover CSV, Excel, JSON, PostgreSQL, MySQL, SQLite, SQL Server,
REST JSON, and Parquet. External packages should use the
[Plugin SDK](plugin-sdk.md) rather than modifying the default connector registry.
