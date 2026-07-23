[CmdletBinding()]
param(
    [string]$Config,
    [string]$OutputDirectory
)

$ErrorActionPreference = "Stop"
$RepositoryRoot = Split-Path -Parent $PSScriptRoot
if (-not $Config) {
    $Config = Join-Path $RepositoryRoot "research\experiment_configs\default.json"
}
if (-not $OutputDirectory) {
    $OutputDirectory = Join-Path $RepositoryRoot "research\benchmark_results\latest"
}
$Python = Join-Path $RepositoryRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "python"
}

Set-Location $RepositoryRoot
& $Python research\reproducibility\run_benchmarks.py --config $Config --output-dir $OutputDirectory
