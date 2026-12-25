[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$projectRoot = (Get-Location).Path
$expectedRootName = 'NYC Urban Mobility & City Services Intelligence'
if ((Split-Path -Leaf $projectRoot) -ne $expectedRootName) {
    throw "Run from project root: $expectedRootName"
}

$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$testScript = Join-Path $projectRoot 'scripts\warehouse\test_snowflake_keypair_connection.py'
$secretPath = Join-Path $env:LOCALAPPDATA 'NYC_Mobility_Snowflake\secrets\dbt_snowflake_private_key_passphrase.dpapi'

foreach ($path in @($python, $testScript, $secretPath)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required connection-test file not found: $path"
    }
}

$protectedText = (Get-Content -LiteralPath $secretPath -Raw -Encoding ASCII).Trim()
$securePassphrase = ConvertTo-SecureString -String $protectedText
$pointer = [IntPtr]::Zero
$plainPassphrase = $null
try {
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassphrase)
    $plainPassphrase = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    $env:DBT_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE = $plainPassphrase

    Write-Host '=== SNOWFLAKE KEY-PAIR AUTHENTICATION CHECK ===' -ForegroundColor Cyan
    Write-Host 'Authentication uses the new local key pair and NYC_DBT_ROLE.'
    Write-Host 'No warehouse parameter is supplied. No SQL statement will be executed.'
    Write-Host 'No dbt run/build, cloud resource creation, or package installation.'

    & $python $testScript
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        throw "Snowflake key-pair authentication check failed with exit code $code."
    }
}
finally {
    Remove-Item Env:\DBT_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE -ErrorAction SilentlyContinue
    if ($pointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
    $plainPassphrase = $null
    $protectedText = $null
    $securePassphrase = $null
}
