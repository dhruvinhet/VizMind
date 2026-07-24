# VizMind Security Audit

## Executive finding

Public deployment is unsafe. There is no authentication, authorization, tenant isolation, rate limiting, upload budget, or shared resource ownership. The application also contains an explicitly named `PluginSandbox` that does not sandbox code; installed plugin imports, constructors, contribution methods, factories, and lifecycle hooks execute with the backend process privileges.

## Critical risks

### S-01 — Unauthenticated data and compute access

All endpoints are public to any reachable client. Attackers can upload data, consume CPU/RAM/disk, invoke the configured LLM/provider account, and retrieve workflows by ID. Add identity, tenant ownership, per-resource authorization, quotas, rate limits, and audit logging before exposure.

### S-02 — Unbounded upload and archive processing

`await file.read()` has no application limit. XLSX is ZIP-based and is opened without preflight limits on entries, compression ratio, expanded bytes, XML dimensions, rows, columns, or strings. Direct backend access permits memory/disk/CPU denial of service; Nginx instead rejects normal files at its small default limit. Implement consistent edge and application limits plus safe Office archive inspection.

### S-03 — Plugin “sandbox” is not an isolation boundary

`importlib.metadata.EntryPoint.load()` imports arbitrary installed code before validation. Constructors and declared methods execute in-process. `PluginSandboxContext` only limits arguments; it cannot prevent filesystem, network, environment, credential, memory, thread, or process access. Rename it and document full trust, or execute untrusted plugins out of process with OS/container isolation, capability policy, signed packages, time/memory limits, and narrow RPC.

### S-04 — Resource exhaustion through full dataset processing

One request can trigger multiple whole-file copies, quadratic column comparisons, full categorical frequencies, full JSON serialization, and browser rendering. Add admission control and strict resource budgets.

## Upload and parsing security

- Filename traversal is mitigated by basename extraction and server-generated storage names.
- Extension is trusted; MIME and magic bytes are ignored. Polyglots/mislabeled files receive upload success.
- No malware scanning, quarantine, content-disposition policy, file deletion endpoint, TTL enforcement, or per-user quota.
- Deterministic content IDs reveal whether identical content was uploaded and merge duplicate uploads within a worker.
- Temporary files persist until graceful worker shutdown; abrupt termination cleanup depends on OS behavior.
- CSV formula injection is not currently an export risk, but any future CSV/Excel export must neutralize formula-leading cells.
- XML/ZIP parser dependency risks require patched libraries and adversarial fixtures.

## SQL and connector security

- Table/schema identifiers use a restrictive regex and quoting; this is a good injection control.
- Database reads use code-generated `SELECT *`, not arbitrary SQL. Nevertheless, unlimited reads and overly privileged credentials are dangerous.
- Postgres default SSL mode `prefer` and absent MySQL TLS policy are unsuitable defaults for sensitive data.
- SQL Server driver text can contain ODBC connection-string separators unless constrained.
- REST follows redirects and accepts public syntax for private/loopback/link-local endpoints: SSRF if user-configurable.
- REST secret redaction is denylist-based and misses custom credential names; query parameters may also contain secrets.
- Connector metadata exposes infrastructure details and local paths.
- NVIDIA base URL is configurable; an incorrect/malicious operator configuration sends the bearer API key to that host. Validate/allowlist in managed deployments.

## API/web security

- CORS uses credentials, all methods, and all headers. With explicit trusted origins this can work, but it is overbroad and undefined without authentication.
- No CSRF design exists. Once cookie authentication is added, SameSite/CSRF protections are required.
- OpenAPI documentation and legacy V1 endpoints remain enabled in production.
- No CSP, HSTS, Permissions-Policy, or cross-origin isolation headers are configured in Nginx. X-Content-Type-Options, X-Frame-Options, and Referrer-Policy are present.
- React text rendering escapes ordinary strings, reducing direct XSS. Vega remains a complex interpreter; never accept arbitrary client/provider Vega specs, and keep generated expressions constrained.
- Settings allow an arbitrary API base URL. This is user-initiated, but can send uploads to a mistaken/malicious origin; validate and warn clearly.
- Error responses hide tracebacks and paths. Request IDs prohibit whitespace, reducing log injection.
- No log redaction policy, security audit trail, retention policy, or correlation with an authenticated actor.

## Secrets and supply chain

- `.env` is ignored and only its keys were inspected; example files contain placeholders.
- Connector persistence requires secret references for recognized sensitive names, a good pattern, but heuristic detection can miss secrets and the persistence layer is unused by the app.
- Python dependencies use version ranges without a lock/hash set. Container builds are not reproducible.
- CI actions and container base images use mutable tags rather than commit/digest pins.
- No SAST, secret scanning workflow, dependency review, Python audit, SBOM, container vulnerability scan, signing, or provenance attestation.
- `npm audit --omit=dev` reported no known production advisories on the audit date; this is time-sensitive and not a substitute for CI monitoring.

## Privacy and AI data handling

- Dataset contents are not sent to the LLM in the current implementation; only the user's query is sent. This is an important privacy property.
- Queries may themselves contain sensitive data. There is no consent notice, provider-region/data-retention disclosure, DLP, or tenant provider policy.
- The frontend receives the complete raw dataset after workflow execution, increasing exposure through browser memory, extensions, devtools, and cached diagnostics.
- No classification, encryption-at-rest policy, deletion SLA, or data-subject/tenant audit capability exists.

## Required controls before release

1. Identity, tenant isolation, authorization, short-lived sessions/tokens, resource ownership, audit trail.
2. Consistent proxy/app upload limits, archive/XML defenses, quotas, malware policy, TTL deletion, and shared encrypted storage.
3. Rate limiting, concurrency/admission control, request/job deadlines, cost quotas, and abuse monitoring.
4. SSRF/egress controls and hardened database TLS/least privilege.
5. Trusted-only plugins or genuine out-of-process isolation and package verification.
6. CSP/HSTS/Permissions-Policy, production docs policy, restricted CORS, and future CSRF design.
7. Locked dependencies, scans, SBOM, signed images/releases, and automated advisory monitoring.

## Security score

**18/100.** Some local safeguards are thoughtful, but foundational public-service controls are absent.
