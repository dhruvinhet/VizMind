# VizMind Studio Frontend Audit

## Executive finding

The React application builds successfully and its ten tests pass. It is visually coherent for a prototype, but it is a thin, session-only happy-path UI rather than a resilient AI analysis studio. It cannot select Excel sheets, inspect a dataset before asking a question, recover from reloads, cancel long work, display progress, or handle large results. It also advertises `.xls` although the backend accepts only `.xlsx`.

## Navigation and routing

- Lazy routing and the shared shell are straightforward and the 404 route works.
- Workflow URLs are not reliably shareable: both frontend state and backend workflow storage are transient/per-worker.
- Breadcrumb text is derived mechanically from URL segments and exposes raw workflow IDs rather than meaningful labels.
- There are no route guards that validate upload/workflow availability before navigation; the workspace handles only the no-upload case after render.
- “New query” retains the previous upload, but there is no explicit replace/clear dataset action in the UI.
- Browser reload loses upload/history/settings while a server-side upload may still exist.

## State management and API integration

- TanStack Query/Zustand ownership is conceptually sound.
- Zustand stores have no persistence, versioning, session identifier, cross-tab synchronization, or server reconciliation.
- Upload metadata is stored only after success; no progress, cancel token, retry action, resumability, or duplicate handling exists.
- The execution mutation accepts only upload ID/query, so encoding and Excel sheet options implemented by the API are unreachable.
- Failed workflow metadata contains an ID, but `normalizeApiError` drops `metadata.workflow_id`, preventing diagnostic retrieval.
- Health UI treats cached data as availability; a failed background refresh can remain green.
- The Axios timeout is 60 seconds, equal to the provider timeout and shorter than total pipeline work.
- API base URL can be changed to arbitrary text with no URL validation, connectivity test, confirmation, or persistence.
- The “compact” density setting is unused.

## Upload flow

1. `accept` includes `.xls`; backend and loader reject it.
2. There is no client-side size/type/signature check or explanation of actual production limits.
3. The whole file is sent with no upload progress.
4. Drag/drop accepts the first file silently and ignores additional files.
5. Selecting the same file after a failure may not fire `change` because the input value is not reset.
6. Invalid file structure is reported only after the user submits a query because the backend upload endpoint does not parse.
7. Excel sheet discovery/selection and header-row selection are absent.
8. No post-upload preview/schema/quality confirmation is shown before LLM execution.
9. The “temporary processing only” statement is incomplete: retention lasts until worker shutdown and there is no user delete control.

## Workflow and visualization UX

- A global blocking overlay shows one static message for the entire workflow; there is no stage progress, elapsed time, cancellation, or background continuation.
- Errors show a generic single message with no field, request ID, workflow ID, retry guidance, or technical details copy action.
- The results page labels every retrieved workflow “Completed workflow” without checking status.
- Visualization is displayed before validation, including when validation is invalid.
- The browser converts every raw row to a new object, clones the spec, and embeds all data. Large files freeze the main thread and multiply memory.
- Vega errors are not cleared when a new `dataset`/`output` is supplied, so a viewer can remain stuck in its prior error state.
- SVG rendering is forced; high-mark charts can be much slower than canvas.
- There is no loading state inside the visualization while dynamic import/embed runs.
- There is no empty-data/zero-result message, data coverage statement, truncation badge, sample disclosure, or downloadable aggregate.
- The “table” renderer is a single Vega text mark, while the actual data preview is a separate HTML table limited to eight rows.
- Chart controls (tooltips policy, legend handling, accessibility summary, export, zoom, color theme) are absent.

## Dataset experience

- Dataset profile is unavailable until after the paid/slow AI workflow.
- The overview returns and renders complete raw rows even though it displays only eight.
- Columns have no type, missingness, uniqueness, sample, or warning explorer despite those fields being in the response.
- Quality score is shown without explaining its components and may imply semantic validity it does not measure.
- `DataTable` uses row indexes as keys, truncates values without a title/detail view, lacks a caption, does not expose sort/filter/pagination, and renders all columns.
- There is no handling for 100–500 columns beyond horizontal scrolling.

## Loading and error states

- Route skeletons are good basic feedback.
- Global overlay lacks `role="status"`, `aria-busy`, focus management, and cancellation.
- Notifications never auto-expire and can grow without bound.
- Errors do not distinguish offline, timeout, 413, unsupported format, provider unavailable, or invalid query.
- Upload/workflow buttons do not present retry actions after failures.
- An error on the workflow detail route removes all cached/partial information from view.

## Accessibility

- Positive: semantic buttons/labels are used in core forms; notification region has `aria-live`; major colors generally have strong contrast.
- Missing skip link and explicit landmarks/heading discipline in dense result panels.
- Mobile sidebar close icon button lacks an accessible label; only the overlay has one.
- Vega chart has no generated text summary/data table linkage.
- Status relies partly on color; text is present, but decorative dots/icons are not hidden from assistive tech.
- Loading overlay does not announce changes or constrain focus.
- Tables lack captions and header scope attributes.
- No automated axe or keyboard-navigation tests exist.

## Component organization and maintainability

- Components are extremely compressed into one-line JSX, making review, instrumentation, and error boundaries harder.
- There is no React error boundary around routes or Vega.
- Workflow response types use extensive `Record<string, unknown>` escape hatches, hiding backend contract drift.
- Artifact query hooks exist but the page uses only the monolithic workflow response, so the extra API layer is dead from the main UX.
- Repeated button/input Tailwind strings should become variants/tokens; product states and focus styles are inconsistent.
- No internationalization, timezone/number-format policy, theme system, or telemetry boundary exists.

## Modern AI-first redesign

Use a three-pane, progressive workflow inspired by Cursor/ChatGPT/Perplexity/Linear while keeping backend architecture unchanged:

1. **Left: data workspace.** Dataset list, sheet/table selector, schema/type badges, quality warnings, search, and bounded preview. Make source and sampling state always visible.
2. **Center: conversational analysis canvas.** Threaded questions, editable prompt, suggested questions derived from schema, stage progress, clarification cards, and result versions. Never hide a long operation behind a modal overlay.
3. **Right: inspector.** Tabs for chart settings, assumptions, validation, lineage, plan trace, and raw spec. Errors should deep-link to the affected field/decision.

Result cards should contain the chart, one-sentence finding, data coverage, confidence/validation badge, alternatives, and actions for refine/export/save. A failed/ambiguous intent should become an inline clarification, not a terminal workflow failure. Persist a session ID and recover task state after reload. Use bounded aggregated data, virtualized previews, and background jobs.

## Priority fixes

1. Align accepted formats; add size checks, upload progress/cancel, sheet discovery, and preview.
2. Replace blocking synchronous UX with job progress and recovery.
3. Stop transferring/rendering full raw datasets; paginate/virtualize and use bounded chart data.
4. Gate chart display on validation, with a deliberate “show anyway” diagnostic option for authorized users.
5. Preserve error request/workflow IDs and add actionable per-code recovery.
6. Persist/reconcile session state and make workflow links reliable.
7. Add Vega/error boundaries, reset errors on new output, accessible chart summaries, and browser/a11y tests.

## Frontend score

**46/100.** The foundation builds and is visually consistent, but product-state resilience, data-scale handling, accessibility, and AI-first interaction are incomplete.
