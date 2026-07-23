#!/usr/bin/env python3
"""Run versioned VizMind experiments through public framework interfaces."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPOSITORY_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.connectors.csv import CSVConnector  # noqa: E402
from app.connectors.models import CSVConnection  # noqa: E402
from app.evaluation.datasets import ScenarioDatasetFactory  # noqa: E402
from app.evaluation.exporters import (  # noqa: E402
    CSVExporter,
    JSONExporter,
    MarkdownExporter,
)
from app.evaluation.reports import BenchmarkReportBuilder  # noqa: E402
from app.evaluation.runner import BenchmarkRunner  # noqa: E402
from app.evaluation.scenarios import (  # noqa: E402
    ScenarioDefinition,
    benchmark_scenario_library,
)
from app.models.intent import AggregationIntent, IntentTensor  # noqa: E402
from app.orchestrator.engine import WorkflowEngine  # noqa: E402


class ReproducibleSemanticService:
    """Deterministic research fixture implementing the public semantic port."""

    def parse(self, query: str) -> IntentTensor:
        if "trend" in query.lower():
            return IntentTensor(
                original_query=query,
                task="trend",
                measures=["value"],
                dimensions=["date"],
                aggregations=[AggregationIntent(measure="value", function="sum")],
                chart_preferences=["line"],
                confidence=1.0,
            )
        measure = "metric_1" if "metric_1" in query else "value"
        return IntentTensor(
            original_query=query,
            task="comparison",
            measures=[measure],
            dimensions=["category"],
            aggregations=[AggregationIntent(measure=measure, function="sum")],
            chart_preferences=["bar"],
            confidence=1.0,
        )


def _read_configuration(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported experiment configuration schema_version")
    if not isinstance(payload.get("scenarios"), list) or not payload["scenarios"]:
        raise ValueError("Experiment configuration must select scenarios")
    iterations = payload.get("iterations", 3)
    if not isinstance(iterations, int) or iterations < 2:
        raise ValueError("iterations must be an integer of at least 2")
    return payload


def _select_definitions(
    configuration: dict[str, Any],
) -> tuple[ScenarioDefinition, ...]:
    library = {item.name: item for item in benchmark_scenario_library()}
    requested = configuration["scenarios"]
    unknown = sorted(set(requested) - set(library))
    if unknown:
        raise ValueError(f"Unknown benchmark scenarios: {', '.join(unknown)}")
    return tuple(
        replace(library[name], iterations=configuration["iterations"])
        for name in requested
    )


def run(config_path: Path, output_directory: Path) -> tuple[Path, ...]:
    configuration = _read_configuration(config_path)
    definitions = _select_definitions(configuration)
    dataset_directory = output_directory / "datasets"
    report_directory = output_directory / "reports"
    report_directory.mkdir(parents=True, exist_ok=True)

    factory = ScenarioDatasetFactory()
    scenarios = tuple(
        factory.materialize(item, dataset_directory) for item in definitions
    )
    engine = WorkflowEngine(
        ReproducibleSemanticService(),
        framework_version=configuration["framework_version"],
    )
    results = BenchmarkRunner(engine).run(
        (
            scenario,
            lambda path=scenario.dataset.path: CSVConnector(CSVConnection(path=path)),
        )
        for scenario in scenarios
    )
    report = BenchmarkReportBuilder().build(
        results,
        framework_version=configuration["framework_version"],
    )

    basename = configuration.get("output_basename", "benchmark-report")
    outputs = (
        (report_directory / f"{basename}.json", JSONExporter().export(report)),
        (report_directory / f"{basename}.csv", CSVExporter().export(report)),
        (report_directory / f"{basename}.md", MarkdownExporter().export(report)),
    )
    for path, content in outputs:
        path.write_text(content, encoding="utf-8", newline="\n")
    return tuple(path for path, _ in outputs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    arguments = parser.parse_args()
    for output in run(arguments.config.resolve(), arguments.output_dir.resolve()):
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
