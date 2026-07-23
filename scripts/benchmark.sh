#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPOSITORY_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
CONFIG="${1:-${REPOSITORY_ROOT}/research/experiment_configs/default.json}"
OUTPUT="${2:-${REPOSITORY_ROOT}/research/benchmark_results/latest}"
PYTHON_BIN="${REPOSITORY_ROOT}/.venv/bin/python"

if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="${PYTHON_BIN_FALLBACK:-python3}"
fi

cd "${REPOSITORY_ROOT}"
"${PYTHON_BIN}" research/reproducibility/run_benchmarks.py --config "${CONFIG}" --output-dir "${OUTPUT}"
