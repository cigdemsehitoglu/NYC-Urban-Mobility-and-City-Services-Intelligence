[CmdletBinding()]
param([int]$Threads = 2)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$prep = Join-Path $PSScriptRoot 'prepare_r_advanced_inputs.py'
$rScript = Join-Path $projectRoot 'R\analytics\advanced\run_advanced_analytics.R'
$sourceRoot = Join-Path $projectRoot 'data\analytics\r_analytics_2024'
$goldRoot = Join-Path $projectRoot 'data\gold\tlc_annual_2024_v1'
$validationRoot = Join-Path $projectRoot 'reports\gold'

foreach ($p in @($python, $prep, $rScript, $sourceRoot, $goldRoot, $validationRoot)) {
    if (-not (Test-Path -LiteralPath $p)) { throw "Required path not found: $p" }
}

$validation = Get-ChildItem -LiteralPath $validationRoot -Directory -Filter 'annual_tlc_gold_postbuild_validation_*' |
    Sort-Object Name -Descending | Select-Object -First 1
if ($null -eq $validation) { throw 'Independent Gold validation report directory not found.' }
$validationJson = Join-Path $validation.FullName 'postbuild_validation.json'
if (-not (Test-Path -LiteralPath $validationJson -PathType Leaf)) { throw "Validation JSON missing: $validationJson" }
$goldEvidence = Get-Content -LiteralPath $validationJson -Raw -Encoding UTF8 | ConvertFrom-Json
if ($goldEvidence.status -ne 'PASS' -or $goldEvidence.checks_passed -ne 44 -or $goldEvidence.checks_failed -ne 0) {
    throw 'Latest independent Gold validation evidence is not 44/44 PASS.'
}

# Find the newest complete snapshot. Keep Test-Path calls parenthesized/separate
# so PowerShell 5.1 parses -and as a logical operator, not a cmdlet parameter.
$snapshotCandidates = @(Get-ChildItem -LiteralPath $sourceRoot -Directory | Sort-Object Name -Descending)
$snapshots = @()
foreach ($candidate in $snapshotCandidates) {
    $hasManifest = Test-Path -LiteralPath (Join-Path $candidate.FullName 'input_manifest.json') -PathType Leaf
    $hasZoneAnnual = Test-Path -LiteralPath (Join-Path $candidate.FullName 'zone_annual.csv') -PathType Leaf
    $hasDaily = Test-Path -LiteralPath (Join-Path $candidate.FullName 'daily.csv') -PathType Leaf
    if ($hasManifest -and $hasZoneAnnual -and $hasDaily) {
        $snapshots += $candidate
    }
}
if ($snapshots.Count -eq 0) {
    throw 'No complete prior R Analytics input snapshot found. Run the completed R Analytics v1 first.'
}
$sourceInput = $snapshots[0].FullName
$runId = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssfffZ')
$advancedInput = Join-Path $projectRoot ("data\analytics\r_analytics_advanced_2024\" + $runId)
$outputDir = Join-Path $projectRoot ("reports\r_analytics\advanced\2024\" + $runId)

$rscriptCommand = Get-Command 'Rscript.exe' -ErrorAction SilentlyContinue
$rscriptPath = if ($null -ne $rscriptCommand) { $rscriptCommand.Source } else { $null }
if (-not $rscriptPath) {
    $rRoot = 'C:\Program Files\R'
    if (Test-Path -LiteralPath $rRoot) {
        foreach ($rDir in (Get-ChildItem -LiteralPath $rRoot -Directory | Sort-Object Name -Descending)) {
            foreach ($candidate in @((Join-Path $rDir.FullName 'bin\Rscript.exe'), (Join-Path $rDir.FullName 'bin\x64\Rscript.exe'))) {
                if (Test-Path -LiteralPath $candidate -PathType Leaf) { $rscriptPath = $candidate; break }
            }
            if ($rscriptPath) { break }
        }
    }
}
if (-not $rscriptPath) { throw 'Rscript.exe not found. Existing R Analytics prerequisite is required.' }

Write-Host '=== ADVANCED R ANALYTICS PREFLIGHT ===' -ForegroundColor Cyan
Write-Host "Python: $python"
Write-Host "Rscript: $rscriptPath"
Write-Host "Existing compact input snapshot (read-only): $sourceInput"
Write-Host "Gold validation: $($goldEvidence.checks_passed)/$($goldEvidence.checks_total) PASS"
Write-Host "New advanced inputs: $advancedInput"
Write-Host "New report output: $outputDir"
Write-Host 'Gold, Silver, Q2 Gold, dbt, and previous R Analytics outputs will remain read-only.'

New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
Write-Host "`n=== PREPARING ADVANCED INPUTS ===" -ForegroundColor Cyan
& $python $prep --project-root $projectRoot --source-input $sourceInput --output-dir $advancedInput
if ($LASTEXITCODE -ne 0) { throw "Advanced input preparation failed (exit $LASTEXITCODE)." }

Write-Host "`n=== RUNNING ADVANCED R ANALYTICS ===" -ForegroundColor Cyan
& $rscriptPath --vanilla $rScript $sourceInput $advancedInput $outputDir
if ($LASTEXITCODE -ne 0) { throw "Advanced R Analytics failed (exit $LASTEXITCODE). Review $outputDir" }

Write-Host "`nAdvanced R Analytics completed: PASS" -ForegroundColor Green
Write-Host "Advanced inputs: $advancedInput"
Write-Host "Advanced reports: $outputDir"
