# Research reproducibility

## Environment

Record the operating system, Python version, CPU, memory, provider configuration,
commit SHA, and experiment configuration. Use Python 3.12 and install from the
root package metadata.

## Execute

```bash
./scripts/setup.sh
./scripts/benchmark.sh
```

Windows:

```powershell
./scripts/setup.ps1
./scripts/benchmark.ps1
```

The benchmark command uses `research/experiment_configs/default.json`. It generates
source datasets deterministically and writes JSON, CSV, and Markdown into a selected
benchmark-results directory. Use `smoke.json` for CI.

## Interpretation

Wall-clock, CPU, and memory measurements vary by machine. Output fingerprints and
repeatability scores evaluate domain reproducibility independently of timings.
Compare performance only across runs with the same environment and configuration.

The dataset catalog and expected artifact contract are in
`research/datasets/catalog.json` and
`research/benchmark_results/expected_output.schema.json`.

Generated result files are not committed by default. Publish immutable results with
the release artifacts and cite VizMind using [CITATION.cff](../../CITATION.cff).
