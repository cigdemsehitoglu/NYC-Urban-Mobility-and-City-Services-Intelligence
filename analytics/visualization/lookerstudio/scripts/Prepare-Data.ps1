param(
    [string]$ProjectRoot = "E:\Projects\NYC Urban Mobility & City Services Intelligence",
    [string]$PythonExe = "",
    [string]$OutputDirectory = ""
)
$ErrorActionPreference = "Stop"
$packRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    $candidate = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $candidate) { $PythonExe = $candidate } else { $PythonExe = "python" }
}
$exporter = Join-Path $packRoot "src\prepare_visualization_data.py"
if (-not (Test-Path -LiteralPath $exporter -PathType Leaf)) { throw "Exporter not found: $exporter" }
$arguments = @($exporter, "--project-root", $ProjectRoot, "--target", "lookerstudio")
if (-not [string]::IsNullOrWhiteSpace($OutputDirectory)) { $arguments += @("--output-dir", $OutputDirectory) }
Write-Host "=== PREPARING LOOKER STUDIO DATA ===" -ForegroundColor Cyan
Write-Host "Project: $ProjectRoot"
Write-Host "Python:  $PythonExe"
Write-Host "Source Gold is read-only; no cloud connector is used."
& $PythonExe @arguments
if ($LASTEXITCODE -ne 0) { throw "Visualization data preparation failed with exit code $LASTEXITCODE." }
Write-Host "DATA PREPARATION: PASS" -ForegroundColor Green
