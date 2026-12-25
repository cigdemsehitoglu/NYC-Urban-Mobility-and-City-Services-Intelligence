[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$projectRoot = (Get-Location).Path
$expectedLeaf = "NYC Urban Mobility & City Services Intelligence"
if ((Split-Path -Leaf $projectRoot) -ne $expectedLeaf) {
    throw "Run this script from the project root: $expectedLeaf"
}
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$script = Join-Path $projectRoot "scripts\warehouse\run_warehouse_validation.py"
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw "Project .venv Python not found." }
if (-not (Test-Path -LiteralPath $script -PathType Leaf)) { throw "Warehouse validation Python runner not found." }

Write-Host "=== WAREHOUSE VALIDATION PREFLIGHT ===" -ForegroundColor Cyan
Write-Host "Project root: $projectRoot"
Write-Host "Python: $python"
Write-Host "Warehouse writes: disabled (no dbt run/build)"
& $python $script --project-root $projectRoot --threads 2
if ($LASTEXITCODE -ne 0) {
    throw "Warehouse Validation failed with exit code $LASTEXITCODE. Review reports\warehouse_validation."
}
