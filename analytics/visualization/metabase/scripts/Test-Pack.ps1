param()
$ErrorActionPreference = "Stop"
$packRoot = Split-Path -Parent $PSScriptRoot
$manifestPath = Join-Path $packRoot "MANIFEST_SHA256.csv"
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw "Manifest not found: $manifestPath" }
$rows = Import-Csv -LiteralPath $manifestPath
$failures = @()
foreach ($row in $rows) {
    $target = Join-Path $packRoot $row.relative_path
    if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
        $failures += "MISSING $($row.relative_path)"
        continue
    }
    $item = Get-Item -LiteralPath $target
    if ([long]$item.Length -ne [long]$row.bytes) { $failures += "SIZE $($row.relative_path)"; continue }
    $hash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $row.sha256.ToLowerInvariant()) { $failures += "SHA256 $($row.relative_path)" }
}
if ($failures.Count -gt 0) {
    $failures | ForEach-Object { Write-Host "FAIL $_" -ForegroundColor Red }
    throw "PACKAGE VALIDATION: FAIL"
}
Write-Host "PACKAGE VALIDATION: PASS" -ForegroundColor Green
Write-Host "Manifest files verified: $($rows.Count)"
Write-Host "Package root: $packRoot"
