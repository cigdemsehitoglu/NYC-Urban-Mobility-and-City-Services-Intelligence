$ErrorActionPreference = "Stop"

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$pythonExe = Join-Path $projectRoot ".venv\Scripts\python.exe"
$builder = Join-Path $projectRoot "scripts\gold\build_tlc_annual_gold.py"
$silverRoot = Join-Path $projectRoot "data\silver\tlc\yellow_trips_2024_spark_incremental_v1"
$goldRoot = Join-Path $projectRoot "data\gold\tlc_annual_2024_v1"

Write-Host "=== ANNUAL TLC GOLD BUILD PREFLIGHT v2 ===" -ForegroundColor Cyan
Write-Host "Python: $pythonExe"
Write-Host "Silver (read-only): $silverRoot"
Write-Host "Existing Q2 Gold (preserved): $(Join-Path $projectRoot 'data\gold\nyc_mobility_services_q2_2024')"
Write-Host "New annual Gold target: $goldRoot"
Write-Host "Expected accepted Silver rows: 41,155,980"
Write-Host "Expected 2024 in-scope rows: 41,155,924"
Write-Host "Expected out-of-year exception rows: 56"

if (-not (Test-Path -LiteralPath $pythonExe -PathType Leaf)) { throw "Project Python not found: $pythonExe" }
if (-not (Test-Path -LiteralPath $builder -PathType Leaf)) { throw "Gold builder not found: $builder" }
if (-not (Test-Path -LiteralPath $silverRoot -PathType Container)) { throw "Spark Silver root not found: $silverRoot" }
if (Test-Path -LiteralPath $goldRoot) { throw "Gold target already exists; refusing to overwrite: $goldRoot" }

& $pythonExe $builder `
    --project-root $projectRoot `
    --silver-root $silverRoot `
    --output-dir $goldRoot `
    --expected-rows 41155980 `
    --expected-files 24 `
    --expected-in-scope-rows 41155924 `
    --expected-out-of-year-rows 56 `
    --threads 2

if ($LASTEXITCODE -ne 0) {
    throw "Annual TLC Gold build failed with exit code $LASTEXITCODE. Review the staging directory reported above."
}
