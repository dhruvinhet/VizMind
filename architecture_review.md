# VizMind Architecture Consistency Audit

## Verdict

The domain packages broadly follow the documented dependency direction and use immutable models well. Runtime composition, however, integrates only file analysis, semantic parsing, planning, validation, explanation, rendering, and transient API stores. Enterprise connectors, durable persistence, the Plugin SDK, and evaluation are separate islands. The repository implements architectural components, but not the claimed integrated product.

## Documented versus actual runtime

| Architectural claim | Actual implementation | Assessment |
|---|---|---|
| Every structured source becomes canonical Dataset | Public workflow accepts only CSV/XLSX/JSON paths; standalone connectors exist | Partial |
| Canonical source lineage | Connector builder labels SQL/REST/Parquet as JSON | Violated |
| Fixed immutable workflow | Stages return copied contexts in correct order | Implemented |
| Dataset → semantic/planning | Semantic and planning receive no dataset schema | Major semantic disconnect |
| Constraint validation before rendering | Ordered before rendering, but invalidity does not gate | Superficial ordering only |
| REST transport only | Routes mostly delegate; API owns separate stores/composition | Mostly, but persistence/workflow lifecycle leaks into transport dependencies |
| Persistence serializes snapshots | Package works in tests but is unused at runtime | Not integrated |
| Plugins contribute factories | SDK registry works in isolation; app has unused `dict` placeholder | Not integrated |
| Evaluation measures public APIs | It uses connector then reloads path through workflow | Partially representative |
| Frontend exclusively `/api/v2` | Yes | Implemented |

## Dependency and layering observations

- Domain modules do not generally import API/frontend/persistence, which is good.
- `orchestrator` directly constructs concrete `DatasetAnalyzer`, `PlanningEngine`, `ConstraintValidator`, `ExplanationEngine`, and `RenderingEngine`. Constructor injection exists, but composition is duplicated in `WorkflowEngine` and `ApiDependencies`.
- Connector-based sources cannot satisfy `WorkflowContext.dataset_path`; the context is path-centric rather than source/dataset-centric.
- Planning/constraints interfaces omit the dataset capability context required for correctness. This is an architectural contract defect in implementation, even if file/module boundaries look clean.
- Rendering output is separated from data, then the frontend mutates the spec to inject all rows. Analytical execution is split implicitly across backend and browser without an explicit transformation-result abstraction.
- `ApplicationContainer.plugin_registry: dict[str, Any]` bypasses the implemented `PluginRegistry` type and is never used.
- API stores duplicate the responsibilities of persistence repositories but with incompatible lifecycle/semantics.
- Settings do not include storage, retention, auth, connector, plugin, queue, or resource-governance configuration.

## Architectural drift

1. **Persistence drift:** durable repositories/retention exist but production intentionally uses transient memory. Documentation describes persistence as an architectural adapter without stating it is disconnected.
2. **Connector drift:** advertised enterprise connectors cannot be selected through API or workflow and lose provenance when used directly.
3. **Plugin drift:** “extensible framework” contributions cannot affect application registries/pipeline. Plugin state is not persisted.
4. **Evaluation drift:** structural metrics reward a consistently wrong but internally valid plan; it does not evaluate analytical truth.
5. **Version drift:** package/release `1.0.0`, frontend `0.1.0`, settings default `0.1.0`, workflow engine default `0.8.0`, and a failing health test.
6. **Deployment drift:** two workers contradict all process-local resource assumptions.
7. **Data model drift:** `Dataset.source_type` permits only CSV/Excel/JSON, incompatible with the connector enum.

## Tight coupling and bypassed abstractions

- `DatasetStage` bypasses `ConnectorFactory`.
- `ApiDependencies` manually builds a renderer-to-engine mapping rather than using renderer/plugin registries.
- `WorkflowEngine` fixes stage order/types and cannot incorporate enabled workflow-stage plugins.
- Constraints and renderer each duplicate chart/channel compatibility mappings; drift is possible despite current tests.
- Frontend understands complete raw workflow internals because the API exposes domain snapshots rather than purpose-built view resources.
- Evaluation requires a connector factory but discards its dataset for workflow execution, coupling back to a path-based scenario.

## Recommended consistency work without redesigning the frozen architecture

1. Establish one composition root that builds storage, connector, renderer, validation, explanation, plugin, and workflow registries from settings.
2. Change workflow input from “path only” to a source/dataset reference resolved by the connector/data layer; retain path as one adapter.
3. Carry a dataset capability/schema context into semantic resolution, planning, constraints, transformation, explanation, and rendering.
4. Use implemented repositories for API resources and run retention; make them shared across workers.
5. Connect enabled plugin contributions to typed registries at controlled startup boundaries.
6. Introduce an explicit bounded query/transformation result between plan/validation and renderer so correctness does not depend on frontend mutation.
7. Generate/version transport DTOs separately from internal snapshots.
8. Use a single authoritative version source at build/runtime.

## Architecture score

**61/100 for internal modularity; 34/100 for runtime consistency.** The components are organized, but several headline subsystems are not part of the running application.
