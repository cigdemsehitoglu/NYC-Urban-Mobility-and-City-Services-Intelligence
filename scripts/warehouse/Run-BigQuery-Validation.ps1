[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$projectRoot = (Get-Location).Path
$expectedLeaf = "NYC Urban Mobility & City Services Intelligence"
if ((Split-Path -Leaf $projectRoot) -ne $expectedLeaf) {
    throw "Run from project root: $expectedLeaf"
}

$dbtProjectDir = Join-Path $projectRoot "dbt"
$profilesDir = Join-Path $projectRoot "config\dbt\bigquery"
$profilesFile = Join-Path $profilesDir "profiles.yml"
$dbtExe = Join-Path $projectRoot ".venv\Scripts\dbt.exe"
$contractTest = Join-Path $dbtProjectDir "tests\warehouse_validation\assert_q2_warehouse_mart_row_counts.sql"
$adcPath = Join-Path $env:APPDATA "gcloud\application_default_credentials.json"

foreach ($path in @($dbtProjectDir, $profilesDir, $profilesFile, $dbtExe, $contractTest, $adcPath)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Required BigQuery validation dependency not found: $path"
    }
}

# Apply the already-verified Windows ADC file only to this process and its child dbt processes.
$env:GOOGLE_APPLICATION_CREDENTIALS = $adcPath

$gcloudCommand = Get-Command gcloud -ErrorAction Stop
$null = & $gcloudCommand.Source auth application-default print-access-token 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "Google ADC token acquisition failed. Run 'gcloud auth application-default login' and retry."
}

$runId = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$reportDir = Join-Path $projectRoot ("reports\warehouse_validation\bigquery\" + $runId)
$targetPath = Join-Path $reportDir "dbt_target"
$logPath = Join-Path $reportDir "dbt_logs"
New-Item -ItemType Directory -Path $targetPath -Force | Out-Null
New-Item -ItemType Directory -Path $logPath -Force | Out-Null

Write-Host "=== BIGQUERY VALIDATION PREFLIGHT ===" -ForegroundColor Cyan
Write-Host "Project: nyc-mobility-intel-2026"
Write-Host "Profile: nyc_mobility_services_intelligence"
Write-Host "Target: bigquery"
Write-Host "Location: europe-west6"
Write-Host "Default dataset: dbt_staging"
Write-Host "ADC: present; token acquired (value withheld)"
Write-Host "dbt: $dbtExe"
Write-Host "Warehouse mutations: DISABLED (no dbt run/build)"
Write-Host "Report: $reportDir"

$common = @(
    "--project-dir", $dbtProjectDir,
    "--profiles-dir", $profilesDir,
    "--target", "bigquery",
    "--target-path", $targetPath,
    "--log-path", $logPath
)

function Invoke-DbtStep {
    param(
        [Parameter(Mandatory=$true)][string]$Name,
        [Parameter(Mandatory=$true)][string[]]$Arguments,
        [Parameter(Mandatory=$true)][string]$LogFile
    )
    Write-Host "`n=== DBT $Name ===" -ForegroundColor Cyan
    $logFilePath = Join-Path $reportDir $LogFile
    & $dbtExe @Arguments 2>&1 | Tee-Object -FilePath $logFilePath
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        throw "dbt $Name failed with exit code $code. Log: $logFilePath"
    }
    Write-Host "dbt $Name`: PASS" -ForegroundColor Green
}

$debugArgs = @("debug", "--project-dir", $dbtProjectDir, "--profiles-dir", $profilesDir, "--target", "bigquery", "--log-path", $logPath)
Invoke-DbtStep -Name "DEBUG" -Arguments $debugArgs -LogFile "dbt_debug.txt"

$compileArgs = @("compile") + $common + @("--threads", "4")
Invoke-DbtStep -Name "COMPILE" -Arguments $compileArgs -LogFile "dbt_compile.txt"

$manifestPath = Join-Path $targetPath "manifest.json"
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
    throw "Compile did not produce manifest.json: $manifestPath"
}
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$nodes = $manifest.nodes
$models = @($nodes.PSObject.Properties | Where-Object { $_.Value.resource_type -eq "model" })
$tests = @($nodes.PSObject.Properties | Where-Object { $_.Value.resource_type -eq "test" })
$contract = @($tests | Where-Object { $_.Value.name -eq "assert_q2_warehouse_mart_row_counts" })
if ($contract.Count -eq 0) {
    throw "Required Q2 mart row-count contract test is absent from the compiled BigQuery manifest."
}

$storeFailures = @($tests | Where-Object { $_.Value.config.store_failures -eq $true })
if ($storeFailures.Count -gt 0) {
    $names = ($storeFailures | ForEach-Object { $_.Value.name }) -join ", "
    throw "Tests configured with store_failures=true were found ($names). Refusing test execution to keep warehouse relations unchanged."
}

Write-Host "`nCompiled models: $($models.Count)" -ForegroundColor Green
Write-Host "Compiled tests: $($tests.Count)" -ForegroundColor Green
Write-Host "Q2 mart row-count contract: PRESENT" -ForegroundColor Green
Write-Host "Tests with store_failures=true: 0" -ForegroundColor Green

# dbt test executes SELECT-based assertions only; it is allowed only after store_failures is confirmed off.
$testArgs = @("test") + $common + @("--threads", "4")
Invoke-DbtStep -Name "TEST" -Arguments $testArgs -LogFile "dbt_test.txt"

$summary = [ordered]@{
    run_id = $runId
    status = "PASS"
    project = "nyc-mobility-intel-2026"
    adapter = "bigquery"
    target = "bigquery"
    location = "europe-west6"
    default_dataset = "dbt_staging"
    dbt_models = $models.Count
    dbt_tests = $tests.Count
    q2_mart_row_count_contract_present = $true
    store_failures_tests = 0
    dbt_debug = "PASS"
    dbt_compile = "PASS"
    dbt_test = "PASS"
    warehouse_mutations = $false
    target_path = $targetPath
}
$summaryPath = Join-Path $reportDir "bigquery_validation_summary.json"
$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $summaryPath -Encoding UTF8

Write-Host "`n=== BIGQUERY VALIDATION: PASS ===" -ForegroundColor Green
Write-Host "Models: $($models.Count) | Tests: $($tests.Count)"
Write-Host "Summary: $summaryPath"
Write-Host "No dbt run/build commands were executed."
