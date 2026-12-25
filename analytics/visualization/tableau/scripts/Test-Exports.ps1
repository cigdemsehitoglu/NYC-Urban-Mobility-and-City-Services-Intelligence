param(
    [Parameter(Mandatory=$true)][string]$ExportDirectory,
    [string]$PythonExe = ""
)
$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($PythonExe)) { $PythonExe = "python" }
$packRoot = Split-Path -Parent $PSScriptRoot
$validator = Join-Path $packRoot "src\validate_visualization_data.py"
if (-not (Test-Path -LiteralPath $validator -PathType Leaf)) { throw "Validator not found: $validator" }
& $PythonExe $validator --export-dir $ExportDirectory
if ($LASTEXITCODE -ne 0) { throw "Export validation failed with exit code $LASTEXITCODE." }
