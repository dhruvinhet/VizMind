# VizMind AI Pipeline Review

## Executive finding

The pipeline is only AI-assisted at intent extraction; everything downstream is deterministic. That is a sound boundary, but the LLM is prompted without the dataset schema and downstream stages trust its claimed fields and roles. Consequently, deterministic components can make a hallucination reproducibly wrong. The implementation currently measures internal consistency, not truth against the dataset.

## Semantic inference

### Strengths

- Temperature is zero for both providers.
- The prompt demands one JSON object and treats the user query as data.
- Pydantic forbids unknown fields and constrains operators/aggregations/confidence.
- Provider errors are translated without leaking raw responses to clients.

### Findings

1. `build_semantic_prompt(query)` contains no column names, inferred types, samples, units, cardinalities, or allowed field vocabulary. Even a perfect model cannot reliably map a query to unseen data.
2. `original_query` supplied by the provider is overwritten, which is good, but `task`, `reasoning`, `confidence`, fields, and roles remain self-reported model claims.
3. Prompt-injection resistance is textual only. Structured output and validation limit shape, not semantic manipulation.
4. The parser accepts the first JSON object anywhere in a response and ignores trailing content. This is tolerant but can select an incidental object.
5. There is no retry with validation feedback, fallback provider, deterministic rules fallback, or clarification turn.
6. Confidence is neither calibrated nor checked against extraction evidence. A hallucinated response may claim 0.99.
7. Field resolution handles exact case-insensitive spelling and a few aggregation prefixes only. It deliberately preserves unknown fields and has no fuzzy/synonym/unit resolution or ambiguity output.
8. Case-fold collisions in real columns are silently resolved by last-write dictionary behavior.

## Planning and chart selection

The planner explores chart, X, Y, color, aggregation, sorting, and filters in a fixed seven-step beam search. Its inputs are only `IntentTensor` fields and roles assigned by the LLM.

### Chart-quality failures

- Trend selection does not verify a temporal/ordered dimension; any LLM-declared dimension can receive a line chart.
- Bar/pie/stacked-bar selection ignores category cardinality. A 50,000-category pie or bar can be selected.
- Pie has no part-to-whole, nonnegative-value, category-count, or total validity rule.
- Histogram ignores distribution sample size, discreteness, bin strategy, and existing aggregation.
- Scatter ignores actual numeric types, sample size, outliers, overplotting, and correlation intent details.
- Stacked bars ignore number of series, negative values, normalization intent, and legibility.
- Table is modeled as a single text mark, not a real multi-column table.
- Horizontal-bar orientation is encoded correctly at the role level, but labels/cardinality are not considered.
- Geographic, box, heatmap, area, KPI, small multiples, error bars, and uncertainty are outside the chart vocabulary.

### Search-quality failures

- Beam search is unnecessary for the small symbolic space yet adds trace size and complexity.
- Alphabetic stable ordering can decide ties without a user-meaningful preference.
- The maximum depth must exactly cover all seven decisions; configuration below seven fails instead of returning a safe partial/table result.
- Confidence blends self-reported LLM confidence with an arbitrary normalized heuristic `(score + 5) / 20`; it is not empirically calibrated.
- Filters and sorts do not influence chart scoring or feasibility.
- Multiple measures/dimensions are sorted alphabetically, so query order and linguistic salience are discarded.
- Only one X, Y, and optional color can be selected; additional requested measures may remain aggregated but unencoded, causing later errors.

## Constraint validation

The 14 symbolic rules are deterministic and well-structured, but they validate only relationships within the plan.

Missing validation includes:

- field existence;
- physical and semantic type agreement;
- aggregation compatibility with actual types;
- filter operator/value compatibility;
- sort field existence;
- temporal ordering and timezone handling;
- cardinality/legibility thresholds;
- null and data-coverage thresholds;
- negative/non-additive measures for composition;
- row count and overplotting;
- source truncation/sampling disclosures;
- statistical validity and misleading axes.

Most importantly, an invalid `ValidationReport` does not fail or branch the workflow. Explanation and rendering execute, and the pipeline ultimately marks the context completed if the renderer accepts the same symbolic shape.

## Explanation quality

- Explanations faithfully restate planner traces and validation results; they do not invent new evidence.
- They do not cite dataset columns, types, cardinality, sample coverage, statistical results, or actual computed insights.
- LLM-provided `reasoning` is presented as recorded rationale even though it is unverified.
- The summary says an intent “produced” a plan even if validation failed.
- Validation errors are placed in decision-step evidence, but the frontend does not display evidence. Top-level explanation warnings exclude validation errors.
- Candidate comparisons report best intermediate scores, which may not be comparable across different decision depths.
- The engine explains why a configuration won, not whether the chart communicates a true or useful result.

## Rendering and result truthfulness

The backend creates a Vega-Lite template with `data: {name: "source"}`. The frontend replaces it with every raw row. Aggregations/filters therefore run in the browser. This means:

- backend validation never executes or verifies the actual transformation result;
- nonexistent fields create blank/incorrect charts client-side;
- large data is transferred and processed twice;
- browser and Vega versions become part of analytical correctness;
- there is no result table against which explanations can be checked.

## Required redesign within the frozen architecture

1. Pass a bounded semantic schema summary into intent extraction; enumerate allowed fields and types.
2. Resolve every referenced field to an explicit column ID, not a free-form string. Unknown/ambiguous fields must trigger clarification or a safe error.
3. Give planning a `DatasetCapabilityProfile` containing types, cardinality, null rates, ranges, row count, sampling status, and units.
4. Make constraints dataset-aware and gate rendering on errors.
5. Add deterministic fallback planning from schema when the LLM fails or confidence is low.
6. Execute/validate transformations server-side or in a shared query layer; render only bounded aggregates/preview rows.
7. Calibrate selection/confidence on labeled evaluation data; report top alternatives and uncertainty honestly.
8. Add golden tests for at least the 100 datasets and query variants in `dataset_test_plan.md`.

## AI quality score

**32/100.** Structured parsing and deterministic traces are solid foundations, but absence of dataset grounding allows confident, validated hallucinations and invalid chart semantics.
