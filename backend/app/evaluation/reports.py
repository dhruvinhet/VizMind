"""Deterministic report aggregation from immutable benchmark results."""

import hashlib
import json

from app.evaluation.metrics import benchmark_summary
from app.evaluation.models import BenchmarkReport, BenchmarkResult


class BenchmarkReportBuilder:
    def build(
        self,
        results: tuple[BenchmarkResult, ...],
        *,
        framework_version: str,
    ) -> BenchmarkReport:
        ordered = tuple(
            sorted(results, key=lambda item: (item.scenario, item.iteration))
        )
        scenario_names = tuple(sorted({result.scenario for result in ordered}))
        scenario_summaries = {
            name: benchmark_summary(
                tuple(result for result in ordered if result.scenario == name)
            )
            for name in scenario_names
        }
        material = json.dumps(
            [result.model_dump(mode="json") for result in ordered],
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        report_id = f"report_{hashlib.sha256(material).hexdigest()[:24]}"
        return BenchmarkReport(
            report_id=report_id,
            framework_version=framework_version,
            summary=benchmark_summary(ordered),
            scenario_summaries=scenario_summaries,
            results=ordered,
        )
