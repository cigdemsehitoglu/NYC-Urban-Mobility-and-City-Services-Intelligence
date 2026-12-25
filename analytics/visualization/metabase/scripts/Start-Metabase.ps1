param(
    [string]$ProjectRoot = "E:\Projects\NYC Urban Mobility & City Services Intelligence",
    [switch]$DownloadRuntime,
    [switch]$EnableLocalOllama
)
$ErrorActionPreference = "Stop"
$installRoot = Join-Path $ProjectRoot "tools\metabase"
$instanceRoot = Join-Path $installRoot "instance"
$jreRoot = Join-Path $installRoot "jre25"
$jarPath = Join-Path $installRoot "metabase-0.66.1.jar"
New-Item -ItemType Directory -Force -Path $installRoot, $instanceRoot | Out-Null

function Get-JavaMajor([string]$JavaPath) {
    $versionText = (& $JavaPath -version 2>&1 | Out-String)
    if ($versionText -match 'version\s+"?(\d+)') { return [int]$Matches[1] }
    return 0
}

$javaExe = $null
$systemJava = Get-Command java.exe -ErrorAction SilentlyContinue
if ($systemJava) {
    $major = Get-JavaMajor $systemJava.Source
    if ($major -ge 25) { $javaExe = $systemJava.Source }
}
if (-not $javaExe) {
    $portable = Join-Path $jreRoot "bin\java.exe"
    if (Test-Path -LiteralPath $portable) { $javaExe = $portable }
}

if (-not $javaExe -and $DownloadRuntime) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $zipPath = Join-Path $installRoot "temurin-jre-25.zip"
    $uri = "https://api.adoptium.net/v3/binary/latest/25/ga/windows/x64/jre/hotspot/normal/eclipse"
    Write-Host "Downloading portable Eclipse Temurin JRE 25..." -ForegroundColor Cyan
    Invoke-WebRequest -Uri $uri -OutFile $zipPath -UseBasicParsing
    $staging = Join-Path $installRoot "jre25_staging"
    if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $staging | Out-Null
    Expand-Archive -LiteralPath $zipPath -DestinationPath $staging -Force
    $found = Get-ChildItem -LiteralPath $staging -Filter java.exe -File -Recurse | Select-Object -First 1
    if ($null -eq $found) { throw "Java 25 executable was not found after extracting the runtime." }
    if (Test-Path $jreRoot) { Remove-Item $jreRoot -Recurse -Force }
    $runtimeHome = Split-Path -Parent (Split-Path -Parent $found.FullName)
    New-Item -ItemType Directory -Force -Path $jreRoot | Out-Null
    Get-ChildItem -LiteralPath $runtimeHome -Force | Copy-Item -Destination $jreRoot -Recurse -Force
    $javaExe = Join-Path $jreRoot "bin\java.exe"
    Remove-Item $staging -Recurse -Force
    Remove-Item $zipPath -Force
}

if (-not $javaExe) {
    throw "Java 25 JRE is required. Current project Java 17 is not changed. Re-run with -DownloadRuntime to add a portable Java 25 under tools\metabase."
}
$javaMajor = Get-JavaMajor $javaExe
if ($javaMajor -lt 25) { throw "Java 25 or later is required; detected Java $javaMajor." }

if (-not (Test-Path -LiteralPath $jarPath)) {
    if (-not $DownloadRuntime) { throw "Metabase JAR not found. Re-run with -DownloadRuntime to download pinned Metabase 0.66.1." }
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $jarUri = "https://downloads.metabase.com/v0.66.1.x/metabase.jar"
    Write-Host "Downloading Metabase OSS 0.66.1..." -ForegroundColor Cyan
    Invoke-WebRequest -Uri $jarUri -OutFile $jarPath -UseBasicParsing
}

$health = "http://localhost:3000/api/health"
try {
    $existing = Invoke-RestMethod -Uri $health -TimeoutSec 3
    if ($existing) {
        Write-Host "Metabase is already responding at http://localhost:3000" -ForegroundColor Green
        Start-Process "http://localhost:3000/"
        return
    }
} catch {}

if ($EnableLocalOllama) { $env:MB_LLM_ALLOWED_NETWORKS = "allow-all" }
$stdout = Join-Path $instanceRoot "metabase_stdout.log"
$stderr = Join-Path $instanceRoot "metabase_stderr.log"
$javaArgs = @("--add-opens=java.base/java.nio=ALL-UNNAMED", "-jar", "`"$jarPath`"")
Write-Host "Starting Metabase 0.66.1 with Java $javaMajor..." -ForegroundColor Cyan
$process = Start-Process -FilePath $javaExe -ArgumentList $javaArgs -WorkingDirectory $instanceRoot -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
$ready = $false
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Seconds 2
    if ($process.HasExited) { break }
    try {
        $response = Invoke-RestMethod -Uri $health -TimeoutSec 2
        if ($response) { $ready = $true; break }
    } catch {}
}
if (-not $ready) {
    if ($process.HasExited) { throw "Metabase exited unexpectedly. Check $stderr and $stdout" }
    throw "Metabase did not become healthy within 180 seconds. Check logs: $stdout and $stderr"
}
Write-Host "Metabase is running. PID: $($process.Id)" -ForegroundColor Green
Write-Host "URL: http://localhost:3000" 
Write-Host "Setup: http://localhost:3000/setup"
Write-Host "Logs: $stdout"
Start-Process "http://localhost:3000/setup"
