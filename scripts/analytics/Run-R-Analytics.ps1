[CmdletBinding()]
param(
    [int]$Threads = 2
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$goldRoot = Join-Path $projectRoot 'data\gold\tlc_annual_2024_v1'
$extractor = Join-Path $PSScriptRoot 'prepare_r_analytics_inputs.py'
$rScript = Join-Path $projectRoot 'R\analytics\run_analytics.R'

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Project Python environment not found: $python"
}
if (-not (Test-Path -LiteralPath $goldRoot -PathType Container)) {
    throw "Validated annual TLC Gold directory not found: $goldRoot"
}
if (-not (Test-Path -LiteralPath $extractor -PathType Leaf)) {
    throw "Python input preparation script not found: $extractor"
}
if (-not (Test-Path -LiteralPath $rScript -PathType Leaf)) {
    throw "R analysis script not found: $rScript"
}

$rscriptCommand = Get-Command 'Rscript.exe' -ErrorAction SilentlyContinue
$rscriptPath = $null
if ($null -ne $rscriptCommand) {
    $rscriptPath = $rscriptCommand.Source
}

if (-not $rscriptPath) {
    $rInstallRoot = 'C:\Program Files\R'
    if (Test-Path -LiteralPath $rInstallRoot -PathType Container) {
        $rDirs = Get-ChildItem -LiteralPath $rInstallRoot -Directory -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending
        foreach ($rDir in $rDirs) {
            $candidates = @(
                (Join-Path $rDir.FullName 'bin\Rscript.exe'),
                (Join-Path $rDir.FullName 'bin\x64\Rscript.exe')
            )
            foreach ($candidate in $candidates) {
                if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                    $rscriptPath = $candidate
                    break
                }
            }
            if ($rscriptPath) { break }
        }
    }
}

if (-not $rscriptPath) {
    throw @"
Rscript.exe was not found. R Analytics uses base R only and needs a local R installation.
Install R for Windows, reopen PowerShell, then run this script again.
No input data or project artifacts were changed by this preflight.
"@
}

$runId = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssfffZ')
$inputDir = Join-Path $projectRoot ("data\analytics\r_analytics_2024\" + $runId)
$reportDir = Join-Path $projectRoot ("reports\r_analytics\2024\" + $runId)

Write-Host '=== R ANALYTICS PREFLIGHT ===' -ForegroundColor Cyan
Write-Host "Project root: $projectRoot"
Write-Host "Python: $python"
Write-Host "Rscript: $rscriptPath"
Write-Host "Gold (read-only): $goldRoot"
Write-Host "Run ID: $runId"
Write-Host "Input snapshot: $inputDir"
Write-Host "Report output: $reportDir"
Write-Host 'R dependencies: base packages only; no CRAN installation required.'

New-Item -ItemType Directory -Path $inputDir -Force | Out-Null
New-Item -ItemType Directory -Path $reportDir -Force | Out-Null

Write-Host "`n=== PREPARING GOLD-DERIVED ANALYTICS INPUTS ===" -ForegroundColor Cyan
& $python $extractor --project-root $projectRoot --gold-root $goldRoot --output-dir $inputDir --expected-trips 41155924 --threads $Threads
if ($LASTEXITCODE -ne 0) {
    throw "R Analytics input preparation failed with exit code $LASTEXITCODE. Review the error above."
}

Write-Host "`n=== RUNNING R ANALYTICS ===" -ForegroundColor Cyan
& $rscriptPath --vanilla $rScript $inputDir $reportDir $runId
if ($LASTEXITCODE -ne 0) {
    throw "R Analytics failed with exit code $LASTEXITCODE. Inputs were retained at: $inputDir"
}

Write-Host "`nR Analytics run completed: PASS" -ForegroundColor Green
Write-Host "Input snapshot: $inputDir"
Write-Host "Reports and plots: $reportDir"
Write-Host 'Gold, Silver, Q2 Gold, dbt, and build artifacts were not modified.'
