# Reproducibility harness

The runner materializes deterministic synthetic data, invokes the public CSV connector and `WorkflowEngine`, and exports the Sprint 14 report without modifying or instrumenting framework modules.

From the repository root:

```bash
./scripts/benchmark.sh research/experiment_configs/default.json research/benchmark_results/latest
```

Use `benchmark.ps1` on Windows. Record the Python, operating system, processor, memory, and commit SHA alongside published measurements. Timing, CPU, and memory values are environment-dependent; output fingerprints and repeatability scores should remain stable for an unchanged release.

Each run creates generated CSV inputs under `datasets/` and JSON, CSV, and Markdown reports under `reports/`. These output directories are intentionally ignored by Git except for the documented examples and schemas.
