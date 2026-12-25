[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ProjectRoot,
    [string]$InputPath
)

$ErrorActionPreference = 'Stop'
$projectRootResolved = (Resolve-Path -LiteralPath $ProjectRoot).Path
$packageRoot = Join-Path $projectRootResolved 'analytics\experimentation\ab_testing'
$python = Join-Path $projectRootResolved '.venv\Scripts\python.exe'
$runner = Join-Path $packageRoot 'src\run_experiment.py'
$config = Join-Path $packageRoot 'config\experiment_config.json'

foreach ($path in @($python, $runner, $config)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required file not found: $path"
    }
}

$arguments = @(
    $runner,
    '--project-root', $projectRootResolved,
    '--config', $config
)
if ($InputPath) {
    $arguments += @('--input-path', $InputPath)
}

Write-Host '=== NYC TLC A/B SIMULATION ===' -ForegroundColor Cyan
Write-Host 'Status: simulation only; no live intervention.'
Write-Host 'External services: none.'
Write-Host 'Warehouse: not accessed by this runner; reads local Gold Parquet only.'

& $python @arguments
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    throw "A/B simulation failed with exit code $exitCode."
}
