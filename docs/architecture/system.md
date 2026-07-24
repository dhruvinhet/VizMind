# System architecture

VizMind is organized as immutable domain layers surrounded by transport,
persistence, extension, evaluation, and presentation adapters.

```text
Structured source
  -> Connector / DatasetAnalyzer
  -> IntentTensor
  -> Planning search
  -> Constraint validation
  -> Explanation
  -> RenderableVisualization
  -> RendererAdapter
  -> WorkflowContext
  -> REST API
  -> VizMind Studio
```

## Architectural rules

- Every source becomes the same canonical immutable Dataset.
- Workflow stages return new contexts rather than mutating earlier state.
- Planning, validation, explanation, and rendering remain deterministic after intent parsing.
- REST routes contain transport concerns only.
- The frontend communicates exclusively with `/api/v2`.
- Persistence serializes snapshots without changing workflow execution.
- Plugins contribute factories through SDK interfaces and an independent registry.
- Evaluation measures public APIs externally.

## Runtime boundaries

The backend is a FastAPI application. The studio is a separately built React
application served by Nginx in production. Nginx proxies `/api/` to the backend.
Provider integrations are selected through environment configuration.

See [backend modules](backend.md), [frontend architecture](frontend.md), and the
[deployment guide](../deployment/production.md).

The extensible chart catalog, ranking lifecycle, and renderer-native alternative
policy are documented in the [visualization platform](visualization-platform.md).
