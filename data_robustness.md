# VizMind Data Robustness Audit

## Verdict

The implementation is deterministic for small, clean, flat CSV/XLSX/JSON fixtures. It is intentionally lossless at ingestion, but that choice is combined with full materialization and rigid parsing, so real business workbooks and large files fail or exhaust resources. Parquet, SQL, and REST exist only through standalone connectors and cannot enter the public workflow.

## Format support matrix

| Source | Actual support | Important unsupported cases |
|---|---|---|
| CSV | Python `csv.reader`, caller-selected encoding, first row header | delimiter/quote sniffing, BOM removal, comments, header offset, multiline operational limits, malformed-row recovery, compressed CSV, locale |
| Excel | `.xlsx`, active/requested sheet, `read_only=True`, `data_only=True` | `.xls`, `.xlsb`, macros policy, multiple tables/sheets, merged/blank headers, title rows, formulas without cached values, encrypted/password files |
| JSON | flat record array or equal-length column arrays | JSONL, nested flattening, root selector, scalar roots, arrays of arrays, streaming, oversized depth |
| Parquet | standalone connector reads selected columns | row-group streaming, row filters, nested/logical types, public API integration, accurate metadata |
| SQL | standalone read-only connectors select one complete table | query builder, joins, predicates, stable ordering, schema discovery, paging, required limits, workflow integration |
| REST | one GET resolving to a record array | pagination, retries, rate limits, streaming, content limits, nested flattening, POST/auth refresh, public workflow integration |

## Required edge-case assessment

| Dataset property | Current behavior | Risk / recommendation |
|---|---|---|
| Missing values | `None` and blank strings are missing; whitespace preserved | Common sentinels (`N/A`, `null`, `-999`) are treated as real values; add configurable missing policy |
| NaN / Infinity | Floats become strings; textual values remain strings | Silent semantic corruption; reject or represent explicitly with warnings |
| Unicode | UTF-8 works; explicit encodings allowed for text files | BOM becomes part of first header; normalization/confusable/case-fold collisions unhandled |
| Merged Excel cells | Non-anchor cells become `None` | Merged headers fail; merged data silently appears missing |
| Multiple sheets | One selected or active sheet only | UI cannot choose a sheet; active sheet may be cover/instructions; expose sheet discovery and selection |
| Duplicate headers | Exact duplicates rejected | Case/Unicode-equivalent duplicates pass then collide in resolution; normalize before uniqueness check |
| Blank headers | Rejected | Correct to reject, but common title/blank columns need a header-row selection UX and diagnostic preview |
| Wrong datatypes | Mixed types collapse to `unknown` | One dirty value can remove numeric/temporal semantics; infer confidence and retain parse-error samples |
| Currency | Usually string | No currency code/symbol/locale parsing; numeric charts fail |
| Percentages | String unless already numeric | `12%` not parsed or scaled; add percent semantic type/normalizer |
| Large files | Entire source and all rows materialized | No safe production size; implement byte/row/column/cell budgets and streaming/sampling |
| 100+ columns | Supported syntactically | Repeated scans and relationship checks grow quickly; planning gets no schema anyway |
| 500+ columns | Materialized and profiled in full | Quadratic relationship discovery and huge response; cap/sampling required |
| Millions of rows | No limit | Multi-copy memory exhaustion and request timeout |
| Duplicate rows | Counted with `set(table.rows)` | Another full hash set; no dedupe action or examples |
| Special characters | Preserved in fields/values | Vega field references generally support them, but case-fold ambiguity and control characters are unvalidated |
| Mixed date formats | Whole column becomes unknown/string | Add locale-aware parse candidates and ambiguity reporting |
| Categorical explosion | Complete frequency map is stored | Memory/response blow-up; top-K sketch plus cardinality only |

## Loader defects and weaknesses

1. `DatasetLoader.load()` calls `read_bytes()` for checksum, then parsers read the file again. Excel/JSON/CSV therefore incur redundant I/O and at least one full source copy.
2. CSV and Excel convert every row to nested tuples before validation. There is no early stop after a row/cell budget.
3. Excel workbook closure is not protected by a `finally` around iteration; an exception during row materialization can delay resource release.
4. Excel dates depend on `openpyxl` conversion and workbook metadata. Timezones and serial-date edge cases are not surfaced.
5. `data_only=True` returns cached formula results; uncached formulas become missing without an explicit formula warning.
6. JSON duplicate-key detection is good, but nested dict/list values are converted with `str()`, producing Python representations rather than structured, portable JSON.
7. JSON column order follows first appearance, so semantically equivalent payloads with different object key order produce different canonical tables and checksums downstream.
8. Empty datasets and all-missing rows are rejected, but all-missing columns inside otherwise valid data are allowed and marked unknown without a quality warning.
9. Headers are not stripped. `"Revenue"` and `" Revenue "` are different columns and query reconciliation will not normalize whitespace.

## Inference defects and weaknesses

- Type inference is all-or-nothing except integer/float promotion. A single nonempty invalid value changes the physical type to `unknown`.
- Numeric text supports only Python `float`: no commas, currency, percentages, parentheses, units, localized decimal separators, or magnitude suffixes.
- Temporal text supports ISO only. Month names, Excel-like dates, mixed granularities, fiscal periods, quarters, weeks, and ambiguous day/month formats are ignored.
- Boolean inference recognizes only `true` and `false`, not yes/no, Y/N, 0/1, on/off, or localized values.
- Identifier detection depends almost entirely on names ending in `_id`/`_key` or sequential values. Postal codes, SKUs, account numbers, UUIDs, and leading-zero IDs are often misclassified.
- High-cardinality strings become `unknown` instead of a usable nominal/identifier type.
- `unique` includes the missing sentinel in its set while `cardinality` excludes missing values, producing subtly different interpretations.
- Sample values are first-seen, not representative; sorted files can bias the semantic context.
- The schema has no unit, currency, timezone, geographic, text, ordinal, duration, or confidence metadata.

## Profiling and relationship defects

- Missing counts call `column_values()` twice per column.
- Duplicate detection builds a full set of rows.
- Exact variance can overflow on extreme magnitudes and is not protected by a structured data error.
- Categorical frequency retains every distinct value; only top five should be retained for routine responses.
- `memory_usage_bytes` measures a JSON rendering, not resident memory, Arrow/Python object cost, or peak memory. It materially underreports actual use.
- Quality score can be high for semantically unusable datasets because it measures completeness, row uniqueness, type consistency, and identifier uniqueness only.
- Relationship discovery compares compatible unique/non-unique pairs and repeatedly extracts full columns. Cross-dataset comparison is O(columns² × rows) and calls `discover()` multiple times.
- Value overlap is exact and type-sensitive; casing, whitespace, zero padding, and normalized identifiers are missed.

## Connector canonicalization defects

`build_canonical_dataset()` labels every non-file source as `source_type="json"`, `loader="json"`, `format="json"`, `encoding="utf-8"`, with creation time at the Unix epoch. This was confirmed by execution. It violates lineage, makes audits misleading, and prevents source-specific behavior. Expand the dataset provenance model and pass real connector metadata through the canonical builder.

## Required production controls

1. Validate declared and decompressed byte size before parsing; enforce row, column, cell, string-length, nesting-depth, category, and response budgets.
2. Store upload streams outside process memory; inspect magic bytes and archive structure; reject encrypted or suspicious Office archives.
3. Add a discovery step returning sheets/tables/header candidates and a small safe preview before full analysis.
4. Use a columnar engine (Arrow/Polars or bounded Pandas) with projection, sampling, typed nulls, and incremental statistics.
5. Separate raw lineage from normalized analytical values; record every coercion and parse failure.
6. Return previews and summarized profiles, never the complete raw dataset in the workflow response.
7. Add explicit quality warnings for unknown/mixed columns, all-null columns, formula cells, stale caches, truncation, and sampling.
8. Use the dataset test matrix in `dataset_test_plan.md` as a release gate.
