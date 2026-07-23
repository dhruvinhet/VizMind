"""Structured evaluation framework failures."""


class EvaluationError(Exception):
    code = "evaluation_error"


class ScenarioError(EvaluationError):
    code = "scenario_error"


class BenchmarkExecutionError(EvaluationError):
    code = "benchmark_execution_error"


class ExportError(EvaluationError):
    code = "export_error"
