$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $ProjectRoot

$script:Results = [System.Collections.Generic.List[object]]::new()

function Invoke-LocalCheck {
    param(
        [string]$Name,
        [string]$Executable,
        [string[]]$Arguments
    )

    Write-Host "`n========== $Name =========="

    & $Executable @Arguments
    $code = $LASTEXITCODE

    $status = if ($code -eq 0) { "PASS" } else { "FAIL" }

    $script:Results.Add([PSCustomObject]@{
        Check = $Name
        Status = $status
        ExitCode = $code
    })

    if ($code -ne 0) {
        throw "$Name failed with exit code $code."
    }

    Write-Host "$Name : PASS"
}

$Python = (Get-Command python -ErrorAction Stop).Source
$Git = (Get-Command git -ErrorAction Stop).Source

$Actionlint = Get-ChildItem `
    (Join-Path $env:LOCALAPPDATA "Programs\actionlint") `
    -Filter actionlint.exe -File -Recurse |
    Select-Object -First 1

$Kubeconform = Get-ChildItem `
    (Join-Path $env:LOCALAPPDATA "Programs\kubeconform") `
    -Filter kubeconform.exe -File -Recurse |
    Select-Object -First 1

if (-not $Actionlint) { throw "Actionlint not found." }
if (-not $Kubeconform) { throw "Kubeconform not found." }

$Cache = Join-Path $env:LOCALAPPDATA "Programs\kubeconform\schema-cache"
New-Item -ItemType Directory -Force $Cache | Out-Null

Invoke-LocalCheck "Python compilation" $Python @(
    "-m", "compileall", "-q",
    "scripts/etl/tlc_incremental_pipeline.py",
    "scripts/etl/test_tlc_incremental_pipeline.py",
    "kubernetes/validation"
)

Invoke-LocalCheck "Manifest security validation" $Python @(
    "kubernetes/validation/validate_manifests.py"
)

Invoke-LocalCheck "Docker configuration validation" $Python @(
    "kubernetes/validation/validate_docker.py"
)

Invoke-LocalCheck "Cross-file integration validation" $Python @(
    "kubernetes/validation/validate_integration_contract.py"
)

Invoke-LocalCheck "ETL recovery integration tests" $Python @(
    "scripts/etl/test_tlc_incremental_pipeline.py"
)

Invoke-LocalCheck "Kubernetes schema validation" $Kubeconform.FullName @(
    "-strict",
    "-summary",
    "-cache", $Cache,
    "kubernetes/compatibility-copies/namespace.yaml",
    "kubernetes/jobs/incremental-etl-integration-test-job.yaml"
)

Invoke-LocalCheck "GitHub Actions lint" $Actionlint.FullName @(
    ".github/workflows/kubernetes-ci.yml"
)

Invoke-LocalCheck "Git unstaged whitespace" $Git @(
    "diff", "--check"
)

Invoke-LocalCheck "Git staged whitespace" $Git @(
    "diff", "--cached", "--check"
)

Write-Host "`n========== LOCAL VALIDATION SUMMARY =========="

$script:Results | Format-Table -AutoSize

$passed = @($script:Results | Where-Object Status -eq "PASS").Count

Write-Host "Passed: $passed / $($script:Results.Count)"

if ($passed -ne $script:Results.Count) {
    throw "LOCAL VALIDATION FAILED."
}

Write-Host "`nALL LOCAL VALIDATIONS: PASS"

Write-Host "`n========== KUBERNETES FILE STATUS =========="
& $Git status --short -- .dockerignore .github/workflows/kubernetes-ci.yml docker/kubernetes kubernetes
