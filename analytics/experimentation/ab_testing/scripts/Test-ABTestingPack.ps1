[CmdletBinding()]
param(
    [string]$PythonExe = ''
)

$ErrorActionPreference = 'Stop'
$packageRoot = Split-Path -Parent $PSScriptRoot
if (-not $PythonExe) {
    $PythonExe = 'python'
}

$required = @(
    'README.md', 'README_TR.md', 'MANIFEST_SHA256.csv', 'config\experiment_config.json',
    'src\run_experiment.py', 'src\nyc_ab_testing\data.py',
    'src\nyc_ab_testing\design.py', 'src\nyc_ab_testing\inference.py',
    'src\nyc_ab_testing\simulation.py', 'src\nyc_ab_testing\reporting.py',
    'tests\test_statistics.py', 'tests\test_design_and_simulation.py',
    'tests\test_gold_input_reader.py', 'tests\test_config_contract.py',
    'docs\STATISTICAL_CORRECTION.md'
)
foreach ($relative in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $packageRoot $relative) -PathType Leaf)) {
        throw "Package validation failed; missing: $relative"
    }
    Write-Host "PASS $relative"
}

$manifestPath = Join-Path $packageRoot 'MANIFEST_SHA256.csv'
$manifestRows = Import-Csv -LiteralPath $manifestPath
foreach ($row in $manifestRows) {
    $filePath = Join-Path $packageRoot $row.relative_path
    if (-not (Test-Path -LiteralPath $filePath -PathType Leaf)) {
        throw "Manifest file missing: $($row.relative_path)"
    }
    $actualHash = (Get-FileHash -LiteralPath $filePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $row.sha256.ToLowerInvariant()) {
        throw "SHA-256 mismatch: $($row.relative_path)"
    }
}
Write-Host "PASS SHA-256 manifest ($($manifestRows.Count) files)"

Push-Location $packageRoot
try {
    & $PythonExe -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) {
        throw "Python unit tests failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
Write-Host 'AB TESTING PACKAGE VALIDATION: PASS' -ForegroundColor Green
