$connections = Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue
if (-not $connections) { Write-Host "No process is listening on port 3000."; return }
$pids = @($connections | Select-Object -ExpandProperty OwningProcess -Unique)
foreach ($processId in $pids) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId"
    if ($process -and $process.CommandLine -match 'metabase.*\.jar') {
        Stop-Process -Id $processId -Force
        Write-Host "Stopped local Metabase process $processId."
    } else {
        Write-Warning "Port 3000 is used by PID $processId, not confirmed as Metabase; leaving it untouched."
    }
}
