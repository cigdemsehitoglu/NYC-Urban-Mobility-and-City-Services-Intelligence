[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

$PythonCommand = Get-Command python -ErrorAction Stop
$KubectlCommand = Get-Command kubectl -ErrorAction Stop
$Python = $PythonCommand.Source
$Kubectl = $KubectlCommand.Source

function Invoke-CheckedCommand {
    param(
        [Parameter(Mandatory = $true)][string]$Label,
        [Parameter(Mandatory = $true)][string]$Executable,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )

    Write-Host ""
    Write-Host ("========== " + $Label + " ==========") -ForegroundColor Cyan
    & $Executable @Arguments
    $NativeExitCode = $LASTEXITCODE
    if ($NativeExitCode -ne 0) {
        throw ($Label + " failed with exit code " + $NativeExitCode + ".")
    }
    Write-Host ("PASS | " + $Label) -ForegroundColor Green
}

$OriginalLocation = (Get-Location).Path
try {
    Set-Location -LiteralPath $ProjectRoot

    Write-Host "NYC URBAN MOBILITY - LOCAL KUBERNETES PREFLIGHT" -ForegroundColor Cyan
    Write-Host ("Project: " + $ProjectRoot)
    Write-Host ("Python: " + $Python)
    Write-Host ("kubectl: " + $Kubectl)
    Write-Host "This preflight does not build Docker images, create a cluster, or apply Kubernetes resources."

    Invoke-CheckedCommand -Label "Python version" -Executable $Python -Arguments @("--version")
    Invoke-CheckedCommand -Label "kubectl client version" -Executable $Kubectl -Arguments @("version", "--client")

    Invoke-CheckedCommand -Label "Python compile checks" -Executable $Python -Arguments @(
        "-m", "compileall", "-q",
        "scripts/etl/tlc_incremental_pipeline.py",
        "scripts/etl/test_tlc_incremental_pipeline.py",
        "scripts/etl/test_tlc_runtime_overrides.py",
        "scripts/etl/fixtures/create_tlc_k8s_fixture.py",
        "scripts/storage",
        "kubernetes/validation"
    )

    $Validators = @(
        "kubernetes/validation/validate_manifests.py",
        "kubernetes/validation/validate_docker.py",
        "kubernetes/validation/validate_integration_contract.py",
        "kubernetes/validation/validate_etl_docker.py",
        "kubernetes/validation/validate_etl_kubernetes.py",
        "kubernetes/validation/validate_resource_governance.py",
        "kubernetes/validation/validate_pod_security_admission.py",
        "kubernetes/validation/validate_image_supply_chain.py",
        "kubernetes/validation/validate_ci_contract.py",
        "kubernetes/validation/validate_kustomize_render.py"
    )

    foreach ($Validator in $Validators) {
        Invoke-CheckedCommand -Label ("Validator: " + $Validator) -Executable $Python -Arguments @($Validator)
    }

    Invoke-CheckedCommand -Label "Incremental ETL failure and recovery tests" -Executable $Python -Arguments @(
        "scripts/etl/test_tlc_incremental_pipeline.py"
    )

    Invoke-CheckedCommand -Label "ETL runtime override integration test" -Executable $Python -Arguments @(
        "scripts/etl/test_tlc_runtime_overrides.py"
    )
    Invoke-CheckedCommand -Label "Local object-store contract tests" -Executable $Python -Arguments @(
        "scripts/storage/test_local_object_store.py"
    )

    Write-Host ""
    Write-Host "====================================================" -ForegroundColor Green
    Write-Host "LOCAL KUBERNETES PREFLIGHT: PASS" -ForegroundColor Green
    Write-Host "No Docker image was built."
    Write-Host "No Kubernetes cluster was created."
    Write-Host "No Kubernetes resource was applied."
    Write-Host "No Git commit or push was performed."
}
finally {
    Set-Location -LiteralPath $OriginalLocation
}
