[CmdletBinding()]
param(
    [string]$PythonCommand = "python"
)

$ErrorActionPreference = "Stop"
$RepositoryRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepositoryRoot

& $PythonCommand -c 'import sys; assert sys.version_info >= (3, 12), "Python 3.12 or newer is required"'
& $PythonCommand -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
& npm.cmd ci --prefix frontend

Write-Host "VizMind setup complete. Activate with: .\.venv\Scripts\Activate.ps1"
