[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$projectRoot = (Get-Location).Path
$expectedLeaf = "NYC Urban Mobility & City Services Intelligence"
if ((Split-Path -Leaf $projectRoot) -ne $expectedLeaf) {
    throw "Run this validation from the project root: $expectedLeaf"
}

$dbtProjectDir = Join-Path $projectRoot "dbt"
$profilesDir = Join-Path $projectRoot "config\dbt\snowflake"
$profilesFile = Join-Path $profilesDir "profiles.yml"
$dbtExe = Join-Path $projectRoot ".venv\Scripts\dbt.exe"
$contractTest = Join-Path $dbtProjectDir "tests\warehouse_validation\assert_q2_warehouse_mart_row_counts.sql"

foreach ($path in @($dbtProjectDir, $profilesDir, $profilesFile, $dbtExe, $contractTest)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Required Snowflake validation dependency not found: $path"
    }
}

# Use only this isolated profile for this process. The default DuckDB profile is untouched.
$env:DBT_PROFILES_DIR = $profilesDir

$runId = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$reportDir = Join-Path $projectRoot ("reports\warehouse_validation\snowflake\" + $runId)
$targetPath = Join-Path $reportDir "dbt_target"
$logPath = Join-Path $reportDir "dbt_logs"
New-Item -ItemType Directory -Path $targetPath -Force | Out-Null
New-Item -ItemType Directory -Path $logPath -Force | Out-Null

Write-Host "=== SNOWFLAKE VALIDATION PREFLIGHT ===" -ForegroundColor Cyan
Write-Host "Account: WKMIPQT-ZK38613"
Write-Host "User: CIGDEMSEHITOGLU"
Write-Host "Database: NYC_MOBILITY"
Write-Host "Default schema: DBT_STAGING"
Write-Host "Role: ACCOUNTADMIN"
Write-Host "Warehouse: COMPUTE_WH"
Write-Host "Authentication: externalbrowser (browser SSO)"
Write-Host "Profile: $profilesFile"
Write-Host "dbt: $dbtExe"
Write-Host "Warehouse mutations: DISABLED (no dbt run/build)"
Write-Host "Report: $reportDir"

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

# dbt debug does not receive --target-path; keep its artifacts/logs in the run folder.
$debugArgs = @(
    "debug",
    "--project-dir", $dbtProjectDir,
    "--profiles-dir", $profilesDir,
    "--target", "snowflake",
    "--log-path", $logPath
)
Invoke-DbtStep -Name "DEBUG" -Arguments $debugArgs -LogFile "dbt_debug.txt"

$common = @(
    "--project-dir", $dbtProjectDir,
    "--profiles-dir", $profilesDir,
    "--target", "snowflake",
    "--target-path", $targetPath,
    "--log-path", $logPath,
    "--threads", "4"
)

$compileArgs = @("compile") + $common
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
    throw "Required Q2 mart row-count contract is absent from the compiled Snowflake manifest."
}
$storeFailures = @($tests | Where-Object { $_.Value.config.store_failures -eq $true })
if ($storeFailures.Count -gt 0) {
    $names = ($storeFailures | ForEach-Object { $_.Value.name }) -join ", "
    throw "Tests configured with store_failures=true were found ($names). Refusing test execution to avoid creating warehouse relations."
}

Write-Host "`nCompiled models: $($models.Count)" -ForegroundColor Green
Write-Host "Compiled tests: $($tests.Count)" -ForegroundColor Green
Write-Host "Q2 mart row-count contract: PRESENT" -ForegroundColor Green
Write-Host "Tests with store_failures=true: 0" -ForegroundColor Green

$testArgs = @("test") + $common
Invoke-DbtStep -Name "TEST" -Arguments $testArgs -LogFile "dbt_test.txt"

$summary = [ordered]@{
    run_id = $runId
    status = "PASS"
    adapter = "snowflake"
    target = "snowflake"
    account = "WKMIPQT-ZK38613"
    database = "NYC_MOBILITY"
    default_schema = "DBT_STAGING"
    role = "ACCOUNTADMIN"
    warehouse = "COMPUTE_WH"
    authenticator = "externalbrowser"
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
$summaryPath = Join-Path $reportDir "snowflake_validation_summary.json"
$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $summaryPath -Encoding UTF8

Write-Host "`n=== SNOWFLAKE VALIDATION: PASS ===" -ForegroundColor Green
Write-Host "Models: $($models.Count) | Tests: $($tests.Count)"
Write-Host "Summary: $summaryPath"
Write-Host "No dbt run/build commands were executed."
