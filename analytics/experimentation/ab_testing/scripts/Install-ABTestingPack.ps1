[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ProjectRoot
)

$ErrorActionPreference = 'Stop'
$sourceRoot = Split-Path -Parent $PSScriptRoot
$destination = Join-Path $ProjectRoot 'analytics\experimentation\ab_testing'

if (-not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) {
    throw "Project root not found: $ProjectRoot"
}
if (-not (Test-Path -LiteralPath (Join-Path $sourceRoot 'README.md') -PathType Leaf)) {
    throw "Package source is incomplete: README.md not found under $sourceRoot"
}
$manifestPath = Join-Path $sourceRoot 'MANIFEST_SHA256.csv'
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
    throw "Package manifest not found: $manifestPath"
}
foreach ($row in (Import-Csv -LiteralPath $manifestPath)) {
    $sourceFile = Join-Path $sourceRoot $row.relative_path
    if (-not (Test-Path -LiteralPath $sourceFile -PathType Leaf)) {
        throw "Manifest file missing: $($row.relative_path)"
    }
    $actualHash = (Get-FileHash -LiteralPath $sourceFile -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $row.sha256.ToLowerInvariant()) {
        throw "SHA-256 mismatch: $($row.relative_path)"
    }
}
if (Test-Path -LiteralPath $destination) {
    throw "Destination already exists. No files were overwritten: $destination"
}

$parent = Split-Path -Parent $destination
New-Item -ItemType Directory -Path $parent -Force | Out-Null
New-Item -ItemType Directory -Path $destination | Out-Null
try {
    Get-ChildItem -LiteralPath $sourceRoot -Force |
        ForEach-Object {
            Copy-Item -LiteralPath $_.FullName -Destination $destination -Recurse -Force
        }

    $required = @(
        'README.md',
        'README_TR.md',
        'config\experiment_config.json',
        'src\run_experiment.py',
        'src\nyc_ab_testing\data.py',
        'tests\test_statistics.py',
        'scripts\Run-ABTestingSimulation.ps1'
    )
    foreach ($relative in $required) {
        $path = Join-Path $destination $relative
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Installed package is missing required file: $relative"
        }
    }

    Write-Host 'A/B testing package installed.' -ForegroundColor Green
    Write-Host "Destination: $destination"
    Write-Host 'No source data, Gold tables, dbt models or warehouse objects were modified.'
}
catch {
    if (Test-Path -LiteralPath $destination) {
        Remove-Item -LiteralPath $destination -Recurse -Force
    }
    throw
}
