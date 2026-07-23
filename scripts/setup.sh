#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPOSITORY_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

cd "${REPOSITORY_ROOT}"
"${PYTHON_BIN}" -c 'import sys; assert sys.version_info >= (3, 12), "Python 3.12 or newer is required"'
"${PYTHON_BIN}" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[dev]'
npm ci --prefix frontend

echo "VizMind setup complete. Activate with: source .venv/bin/activate"
