"""Sprint 15 release-package integrity tests."""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parents[2]


def test_required_release_assets_exist() -> None:
    required = (
        ".github/workflows/ci.yml",
        ".github/workflows/release.yml",
        ".github/workflows/security.yml",
        ".github/dependabot.yml",
        "CHANGELOG.md",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "SECURITY.md",
        "LICENSE",
        "CITATION.cff",
        ".env.production.example",
        "docker/backend.Dockerfile",
        "docker/frontend.Dockerfile",
        "docker/compose.production.yml",
        "scripts/setup.sh",
        "scripts/setup.ps1",
        "scripts/benchmark.sh",
        "scripts/benchmark.ps1",
        "research/reproducibility/run_benchmarks.py",
        "research/datasets/catalog.json",
        "research/benchmark_results/expected_output.schema.json",
        "research/experiment_configs/default.json",
        "research/experiment_configs/smoke.json",
    )
    assert not [path for path in required if not (ROOT / path).is_file()]


def test_python_distribution_metadata() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert metadata["project"]["version"] == "1.0.0"
    assert metadata["project"]["requires-python"] == ">=3.12"
    assert metadata["build-system"]["build-backend"] == "setuptools.build_meta"
    assert "dev" in metadata["project"]["optional-dependencies"]


def test_ci_workflows_are_valid_yaml_with_expected_jobs() -> None:
    ci = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    release = yaml.safe_load(
        (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    )
    assert {"backend", "frontend", "research-package", "containers"} <= set(ci["jobs"])
    assert {"release", "containers"} == set(release["jobs"])


def test_production_compose_and_health_check() -> None:
    compose = yaml.safe_load(
        (ROOT / "docker/compose.production.yml").read_text(encoding="utf-8")
    )
    assert set(compose["services"]) == {"backend", "frontend"}
    assert "/api/v2/ready" in " ".join(
        compose["services"]["backend"]["healthcheck"]["test"]
    )
    assert compose["services"]["backend"]["read_only"] is True
    assert compose["services"]["backend"]["volumes"] == [
        "vizmind-data:/var/lib/vizmind"
    ]
    assert compose["services"]["frontend"]["read_only"] is True


def test_experiment_configuration_and_catalog_are_consistent() -> None:
    default = json.loads(
        (ROOT / "research/experiment_configs/default.json").read_text(encoding="utf-8")
    )
    smoke = json.loads(
        (ROOT / "research/experiment_configs/smoke.json").read_text(encoding="utf-8")
    )
    catalog = json.loads(
        (ROOT / "research/datasets/catalog.json").read_text(encoding="utf-8")
    )
    catalog_names = {item["scenario"] for item in catalog["datasets"]}
    assert default["schema_version"] == smoke["schema_version"] == 1
    assert set(default["scenarios"]) == catalog_names
    assert set(smoke["scenarios"]) <= catalog_names
    assert default["iterations"] >= 2


def test_citation_metadata_matches_release() -> None:
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    assert citation["version"] == "1.0.0"
    assert citation["license"] == "MIT"
    assert citation["type"] == "software"


def test_relative_markdown_links_resolve() -> None:
    markdown_files = (
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "SECURITY.md",
        *(ROOT / "docs").rglob("*.md"),
        *(ROOT / "research").rglob("*.md"),
    )
    link_pattern = re.compile(r"\[[^]]+\]\(([^)]+)\)")
    broken: list[str] = []
    for document in markdown_files:
        for target in link_pattern.findall(document.read_text(encoding="utf-8")):
            clean = target.strip("<>").split("#", maxsplit=1)[0]
            if not clean or clean.startswith(("http://", "https://", "mailto:")):
                continue
            if not (document.parent / clean).resolve().exists():
                broken.append(f"{document.relative_to(ROOT)} -> {target}")
    assert not broken


def test_bootstrap_and_benchmark_scripts_are_strict_and_portable() -> None:
    setup = (ROOT / "scripts/setup.sh").read_text(encoding="utf-8")
    benchmark = (ROOT / "scripts/benchmark.sh").read_text(encoding="utf-8")
    powershell_setup = (ROOT / "scripts/setup.ps1").read_text(encoding="utf-8")
    assert setup.startswith("#!/usr/bin/env bash\nset -euo pipefail")
    assert benchmark.startswith("#!/usr/bin/env bash\nset -euo pipefail")
    assert "-e '.[dev]'" in setup
    assert "run_benchmarks.py" in benchmark
    assert '$ErrorActionPreference = "Stop"' in powershell_setup


def test_smoke_benchmark_produces_all_report_formats(tmp_path: Path) -> None:
    environment = {**os.environ, "PYTHONPATH": str(ROOT / "backend")}
    completed = subprocess.run(
        (
            sys.executable,
            str(ROOT / "research/reproducibility/run_benchmarks.py"),
            "--config",
            str(ROOT / "research/experiment_configs/smoke.json"),
            "--output-dir",
            str(tmp_path),
        ),
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    reports = tmp_path / "reports"
    assert {path.suffix for path in reports.iterdir()} == {".json", ".csv", ".md"}
    report = json.loads((reports / "smoke-benchmark.json").read_text(encoding="utf-8"))
    assert len(report["results"]) == 2
    assert report["summary"]["total_runs"] == 2
