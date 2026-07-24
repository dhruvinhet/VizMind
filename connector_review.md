# VizMind Connector Audit

## Executive finding

Nine connector classes are registered and unit-tested in isolation, but none is reachable from the REST API or main `WorkflowEngine`. The public product supports only temporary CSV/XLSX/JSON file uploads. Connector-produced datasets are also mislabeled as JSON, so the advertised canonical lineage is incorrect.

## Cross-connector findings

1. `ApplicationContainer` does not build `ConnectorRegistry` or `ConnectorFactory`; `DatasetStage` calls `DatasetAnalyzer` directly on a path.
2. `build_canonical_dataset` hard-codes JSON provenance for SQL, REST, and Parquet.
3. Every connector fully materializes source records before inference; there is no stream/batch interface.
4. No shared quotas, cancellation, observability, retry policy, schema preview, incremental checkpoints, or lineage ID exists.
5. The configuration union is strongly typed, but no API endpoint safely creates/tests/uses configurations.
6. Metadata can expose filesystem paths, database host/database names, REST endpoints, drivers, and schemas. This must be authorization-scoped if exposed.

## Connector-by-connector review

### CSV

- Wraps the restrictive `DatasetAnalyzer` loader.
- Supports one path and encoding; no delimiter, quote, escape, header row, compression, or locale configuration.
- Metadata rereads the whole file for checksum.
- Large inputs are read once for metadata/checksum and again for parsing.

### Excel

- Supports `.xlsx` only and one sheet.
- No workbook discovery, named range/table selection, header selection, formula policy, password handling, macro policy, or merged-cell policy.
- API/UI mismatch: frontend accepts `.xls`, backend rejects it.

### JSON

- Supports only flat array-of-object or object-of-equal-array shapes.
- No JSON Lines, nested flattening, record path, streaming, or size/depth controls.

### SQLite

- Opens an explicit read-only URI and enables `query_only`, which is good.
- Accepts an arbitrary local path. If ever exposed directly, constrain it to approved storage roots.
- `SELECT *` plus optional limit has no deterministic `ORDER BY`.
- `fetchall()` can exhaust memory.

### PostgreSQL

- Uses server-enforced `default_transaction_read_only=on`.
- SSL defaults to `prefer`, which can downgrade confidentiality; production should require/verify TLS by policy.
- No statement timeout, application name, pool, cancellation, server-side cursor, schema discovery, or stable ordering.
- Configuration permits an unlimited read by default.

### MySQL

- Sets the next transaction read-only, then issues version/read queries.
- TLS options are absent; credentials/data may traverse an unverified connection depending on server/client defaults.
- No statement timeout, server-side cursor, pool, cancellation, or stable ordering.
- Charset is caller-controlled without an allowlist.

### SQL Server

- `ApplicationIntent=ReadOnly` is a routing intent, not a complete authorization boundary. Least-privilege DB credentials remain mandatory.
- Driver name is interpolated into a connection string; Pydantic only requires nonempty text. ODBC connection-string delimiters should be rejected/escaped.
- No query timeout, pool, cancellation, stable ordering, or server-side paging.
- `TOP` without `ORDER BY` is nondeterministic.

### REST

- Follows redirects and accepts any HTTP(S) endpoint. If configured by untrusted users, this is SSRF to loopback, link-local/cloud metadata, internal DNS, and private networks.
- No DNS rebinding defense, IP allow/deny policy, redirect revalidation, response byte limit, pagination, retry/backoff, rate-limit handling, or content-type requirement.
- Query parameters may contain secrets but the persistence detector only recognizes names heuristically.
- Secret-header filtering is an incomplete denylist; custom credential headers can leak through metadata.
- Only dot-separated object keys and a final list of flat records are supported.

### Parquet

- Opens metadata efficiently but then calls `read()` and `to_pylist()` for the whole selection.
- Row-group streaming, predicate pushdown, row limits, and nested/logical type policies are absent.
- Decimal, binary, list, struct, timezone, and other unsupported scalars are stringified.
- Checksum metadata rereads the entire file.

## Database query safety

Table/schema identifiers are restricted to a conservative identifier regex and quoted, substantially reducing injection. Remaining risks are operational: unbounded `SELECT *`, nondeterministic limits, overly privileged credentials, metadata disclosure, and connection-string handling. Do not add free-form SQL to the current API without parameterization, query parsing/allowlisting, resource governance, and read replicas.

## Required implementation sequence

1. Correct the canonical provenance model and builder signature.
2. Add a connector execution service to application composition; keep credentials in a secret manager.
3. Add connection tests/schema discovery and bounded preview endpoints with authorization.
4. Require projection and row limits; implement streaming/server-side cursors and deterministic order.
5. Add network egress policy for REST/database connectors.
6. Integrate connector datasets into the same dataset-grounded workflow path without temporary path assumptions.
7. Add contract suites against real Postgres, MySQL, SQL Server, SQLite, REST pagination, and Parquet logical types.
