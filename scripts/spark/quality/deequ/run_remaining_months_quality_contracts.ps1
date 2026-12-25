$ErrorActionPreference = "Stop"

# ============================================================
# PROJECT CONFIGURATION
# ============================================================

$Root = "E:\Projects\NYC Urban Mobility & City Services Intelligence"
$DeequRoot = "D:\NYC_Mobility_Deequ_Cluster"

$DeequPython = Join-Path $DeequRoot "environment\.venv\Scripts\python.exe"
$SparkHome = Join-Path $DeequRoot "runtime\spark-4.1.4-bin-hadoop3"
$HadoopHome = Join-Path $DeequRoot "runtime\hadoop-3.4.2-native"

$JavaHome = "C:\Program Files\Eclipse Adoptium\jdk-17.0.21.10002-hotspot"

$ContractScript = Join-Path $Root "scripts\spark\quality\deequ\run_monthly_quality_contract.py"

$SilverRoot = Join-Path $Root "data\silver\tlc\yellow_trips_2024_spark_incremental_v1"

$IvyCache = Join-Path $DeequRoot "ivy-cache"
$SparkLocal = Join-Path $DeequRoot "spark-local"

$ReportDir = Join-Path $Root "reports\spark\deequ"
$LogDir = Join-Path $ReportDir "execution_logs"

$BatchRunId = Get-Date -Format "yyyyMMdd_HHmmss_fff"

$SummaryJson = Join-Path $ReportDir "deequ_remaining_months_2024_$BatchRunId.json"
$SummaryCsv = Join-Path $ReportDir "deequ_remaining_months_2024_$BatchRunId.csv"

$ExpectedMonthlyTotals = [ordered]@{
    "2024-02" = 3007526
    "2024-03" = 3582628
    "2024-04" = 3514289
    "2024-05" = 3723833
    "2024-06" = 3539193
    "2024-07" = 3076903
    "2024-08" = 2979183
    "2024-09" = 3633030
    "2024-10" = 3833771
    "2024-11" = 3646369
    "2024-12" = 3668371
}

$ExpectedAnnualAccepted = [long]41155980
$ExpectedAnnualRejected = [long]13740
$ExpectedAnnualTotal = [long]41169720

$JanuaryAccepted = [long]2963738
$JanuaryRejected = [long]886
$JanuaryTotal = [long]2964624

$TimeoutMinutes = 30

$Results = New-Object System.Collections.Generic.List[object]

$FatalError = $null

# ============================================================
# PROCESS HELPERS
# ============================================================

function Get-ExactAppProcesses {
    param(
        [string]$ApplicationName
    )

    return @(
        Get-CimInstance Win32_Process |
            Where-Object {
                $_.CommandLine -and
                $_.CommandLine.Contains($ApplicationName)
            }
    )
}

function Clear-ExactAppProcesses {
    param(
        [string]$ApplicationName,
        [int]$RootProcessId
    )

    $Found = @(Get-ExactAppProcesses -ApplicationName $ApplicationName)

    if ($Found.Count -eq 0) {
        return "NO_ORPHANS"
    }

    Write-Host "Found leftover processes for this completed application."

    # Allow normal process shutdown first.
    for ($Attempt = 1; $Attempt -le 5; $Attempt++) {

        Start-Sleep -Seconds 2

        $Found = @(Get-ExactAppProcesses -ApplicationName $ApplicationName)

        if ($Found.Count -eq 0) {
            return "NATURAL_CLEANUP"
        }
    }

    # Terminate the exact root tree only if its identity still matches.
    $RootMatch = @(
        $Found |
            Where-Object {
                $_.ProcessId -eq $RootProcessId
            }
    )

    if ($RootMatch.Count -eq 1) {

        $CurrentRoot = Get-CimInstance Win32_Process `
            -Filter "ProcessId = $RootProcessId" `
            -ErrorAction SilentlyContinue

        if (
            $CurrentRoot -and
            $CurrentRoot.CommandLine -and
            $CurrentRoot.CommandLine.Contains($ApplicationName)
        ) {
            & "$env:SystemRoot\System32\taskkill.exe" `
                /PID $RootProcessId `
                /T `
                /F 2>&1 | Out-Null
        }
    }

    Start-Sleep -Seconds 2

    # Clean up only processes whose command lines contain this
    # unique application name.
    $Found = @(Get-ExactAppProcesses -ApplicationName $ApplicationName)

    foreach ($Item in $Found) {

        $Current = Get-CimInstance Win32_Process `
            -Filter "ProcessId = $($Item.ProcessId)" `
            -ErrorAction SilentlyContinue

        if (
            $Current -and
            $Current.CommandLine -and
            $Current.CommandLine.Contains($ApplicationName)
        ) {
            Stop-Process `
                -Id $Item.ProcessId `
                -Force `
                -ErrorAction SilentlyContinue
        }
    }

    Start-Sleep -Seconds 2

    $Remaining = @(Get-ExactAppProcesses -ApplicationName $ApplicationName)

    if ($Remaining.Count -eq 0) {
        return "CLEANED"
    }

    Write-Warning "Some processes remain for $ApplicationName"

    $Remaining |
        Select-Object ProcessId, ParentProcessId, Name |
        Format-Table -AutoSize

    return "REMAINING"
}

# ============================================================
# PREFLIGHT
# ============================================================

Write-Host "`n============================================================" -ForegroundColor Cyan
Write-Host "NYC TLC DEEQU REMAINING MONTHS - 2024"
Write-Host "Batch ID: $BatchRunId"
Write-Host "============================================================" -ForegroundColor Cyan

foreach ($Path in @(
    $Root,
    $DeequPython,
    $SparkHome,
    $HadoopHome,
    $JavaHome,
    $ContractScript,
    $SilverRoot,
    $IvyCache,
    $SparkLocal
)) {
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Required path not found: $Path"
    }
}

New-Item -ItemType Directory -Path $ReportDir -Force | Out-Null
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

foreach ($Path in @($SummaryJson, $SummaryCsv)) {
    if (Test-Path -LiteralPath $Path) {
        throw "Refusing to overwrite: $Path"
    }
}

$ContractSource = [System.IO.File]::ReadAllText($ContractScript)

if (-not $ContractSource.Contains("global ACTIVE_SPARK_SESSION")) {
    throw "Spark lifecycle global declaration is missing."
}

if (-not $ContractSource.Contains("runner.addAnalyzer(analyzer)")) {
    throw "Supported Deequ Analyzer API is missing."
}

if ($ContractSource.Contains(".addAnalyzers(analyzers)")) {
    throw "Unsupported addAnalyzers API remains."
}

$AstCode = "import ast, pathlib, sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')); print('Contract AST: PASS')"

& $DeequPython -c $AstCode $ContractScript

if ($LASTEXITCODE -ne 0) {
    throw "Contract Python syntax check failed."
}

# ============================================================
# SPARK ENVIRONMENT
# ============================================================

$env:JAVA_HOME = $JavaHome
$env:SPARK_HOME = $SparkHome
$env:HADOOP_HOME = $HadoopHome

$env:SPARK_LOCAL_DIRS = $SparkLocal
$env:SPARK_LOCAL_IP = "127.0.0.1"

$env:PYSPARK_PYTHON = $DeequPython
$env:PYSPARK_DRIVER_PYTHON = $DeequPython
$env:SPARK_VERSION = "4.1"
$env:PYTHONUNBUFFERED = "1"

$env:PATH = "$JavaHome\bin;$SparkHome\bin;$HadoopHome\bin;$env:PATH"

$PythonPathParts = @(
    (Join-Path $SparkHome "python")
)

$Py4jZip = Get-ChildItem `
    -LiteralPath (Join-Path $SparkHome "python\lib") `
    -Filter "py4j-*.zip" `
    -File |
    Select-Object -First 1

if (-not $Py4jZip) {
    throw "Py4J ZIP not found."
}

$PythonPathParts += $Py4jZip.FullName

if ($env:PYTHONPATH) {
    $PythonPathParts += $env:PYTHONPATH
}

$env:PYTHONPATH = $PythonPathParts -join ";"

Write-Host "`nPreflight: PASS" -ForegroundColor Green
Write-Host "Spark: 4.1.4"
Write-Host "PyDeequ: 1.7.0"
Write-Host "Deequ: 2.0.18-spark-4.1"
Write-Host "Execution mode: sequential local[2]"
Write-Host "Months: February-December 2024"

# ============================================================
# ONE-TIME CLEANUP CONSENT
# ============================================================

Write-Host "`nA completed monthly run may leave child JVM/Python processes." -ForegroundColor Yellow
Write-Host "The runner will only clean up processes matching that run's unique application name."
Write-Host "No unrelated Java/Python processes or project data will be touched."

$CleanupConsent = Read-Host "Allow cleanup of exact leftover processes from completed monthly runs? (YES/NO)"

if ($CleanupConsent -ine "YES") {
    throw "Cleanup permission not granted. No monthly runs started."
}

# ============================================================
# SEQUENTIAL MONTHLY EXECUTION
# ============================================================

foreach ($Month in $ExpectedMonthlyTotals.Keys) {

    $ExpectedRows = [long]$ExpectedMonthlyTotals[$Month]

    $MonthToken = $Month.Replace("-", "")
    $RunId = "${BatchRunId}_$MonthToken"

    $AppName = "NYC-TLC-Deequ-Quality-Contract-$RunId"

    $ReportPath = Join-Path `
        $ReportDir `
        "deequ_quality_contract_$Month`_$RunId.json"

    $StdoutPath = Join-Path `
        $LogDir `
        "deequ_stdout_$Month`_$RunId.log"

    $StderrPath = Join-Path `
        $LogDir `
        "deequ_stderr_$Month`_$RunId.log"

    Write-Host "`n============================================================" -ForegroundColor Cyan
    Write-Host "MONTH: $Month"
    Write-Host "Expected source rows: $('{0:N0}' -f $ExpectedRows)"
    Write-Host "Application: $AppName"
    Write-Host "============================================================" -ForegroundColor Cyan

    $Record = [PSCustomObject]@{
        Month = $Month
        RunId = $RunId
        Status = "NOT_STARTED"
        ExitCode = $null
        AcceptedRows = $null
        RejectedRows = $null
        TotalRows = $null
        ExpectedSourceRows = $ExpectedRows
        AcceptedConstraints = $null
        RejectedConstraints = $null
        TotalConstraints = $null
        FailedConstraints = $null
        ReportStatus = $null
        ProductionDataModified = $null
        ProcessCleanup = "NOT_CHECKED"
        ElapsedSeconds = $null
        ReportPath = $ReportPath
        StdoutPath = $StdoutPath
        StderrPath = $StderrPath
        Error = $null
    }

    $MonthRoot = Join-Path $SilverRoot "partitions\$Month"

    if (-not (Test-Path -LiteralPath $MonthRoot -PathType Container)) {
        $Record.Status = "MISSING_PARTITION"
        $Record.Error = "Monthly Silver partition not found."
        $Results.Add($Record)
        $FatalError = "$Month partition is missing."
        break
    }

    if (
        (Test-Path -LiteralPath $ReportPath) -or
        (Test-Path -LiteralPath $StdoutPath) -or
        (Test-Path -LiteralPath $StderrPath)
    ) {
        $Record.Status = "OUTPUT_COLLISION"
        $Record.Error = "One or more output paths already exist."
        $Results.Add($Record)
        $FatalError = "Output collision for $Month."
        break
    }

    $ExistingProcesses = @(Get-ExactAppProcesses -ApplicationName $AppName)

    if ($ExistingProcesses.Count -gt 0) {
        $Record.Status = "EXISTING_PROCESS"
        $Record.Error = "A matching application process already exists."
        $Results.Add($Record)
        $FatalError = "Existing application process found for $Month."
        break
    }

    $StartedAt = Get-Date
    $Process = $null
    $TimedOut = $false

    try {

        $Arguments = @(
            "`"$ContractScript`"",
            "`"$SilverRoot`"",
            $Month,
            "`"$IvyCache`"",
            "`"$SparkLocal`"",
            "`"$ReportPath`"",
            "`"$AppName`""
        )

        $Process = Start-Process `
            -FilePath $DeequPython `
            -ArgumentList $Arguments `
            -WorkingDirectory $Root `
            -PassThru `
            -NoNewWindow `
            -RedirectStandardOutput $StdoutPath `
            -RedirectStandardError $StderrPath

        Write-Host "Started Python PID: $($Process.Id)" -ForegroundColor Green

        while ($true) {

            $Process.Refresh()

            if ($Process.HasExited) {
                break
            }

            if (((Get-Date) - $StartedAt) -gt [TimeSpan]::FromMinutes($TimeoutMinutes)) {
                $TimedOut = $true
                break
            }

            Start-Sleep -Seconds 15

            $Process.Refresh()

            if (-not $Process.HasExited) {

                $StdoutBytes = 0
                $StderrBytes = 0

                if (Test-Path -LiteralPath $StdoutPath) {
                    $StdoutBytes = (Get-Item -LiteralPath $StdoutPath).Length
                }

                if (Test-Path -LiteralPath $StderrPath) {
                    $StderrBytes = (Get-Item -LiteralPath $StderrPath).Length
                }

                $ElapsedMinutes = [math]::Round(
                    ((Get-Date) - $StartedAt).TotalMinutes,
                    1
                )

                Write-Host "[$Month] Running | elapsed: $ElapsedMinutes min | stdout: $StdoutBytes bytes | stderr: $StderrBytes bytes"

                if (Test-Path -LiteralPath $StdoutPath) {
                    Get-Content -LiteralPath $StdoutPath -Tail 3 |
                        ForEach-Object {
                            Write-Host "  $_"
                        }
                }
            }
        }

        if ($TimedOut) {

            $Record.Status = "TIMEOUT"
            $Record.Error = "Monthly execution exceeded $TimeoutMinutes minutes. Process left running for inspection."
            $Record.ElapsedSeconds = [math]::Round(
                ((Get-Date) - $StartedAt).TotalSeconds,
                1
            )

            $Results.Add($Record)

            $FatalError = "$Month timed out. No subsequent month was started."

            break
        }

        $Process.Refresh()

        $ExitCode = [int]$Process.ExitCode

        $Record.ExitCode = $ExitCode

        $Record.ElapsedSeconds = [math]::Round(
            ((Get-Date) - $StartedAt).TotalSeconds,
            1
        )

        Write-Host "`n[$Month] Python exit code: $ExitCode"

        # ----------------------------------------------------
        # Read report, if generated.
        # ----------------------------------------------------

        $Report = $null

        if (Test-Path -LiteralPath $ReportPath -PathType Leaf) {

            $Report = Get-Content -LiteralPath $ReportPath -Raw |
                ConvertFrom-Json

            $Record.ReportStatus = $Report.status

            $Record.AcceptedRows = [long]$Report.scope.accepted_rows
            $Record.RejectedRows = [long]$Report.scope.rejected_rows
            $Record.TotalRows = [long]$Report.scope.total_rows

            $Record.AcceptedConstraints = [int]$Report.verification.accepted.constraint_count
            $Record.RejectedConstraints = [int]$Report.verification.rejected.constraint_count

            $Record.TotalConstraints = [int]$Report.summary.total_constraints
            $Record.FailedConstraints = [int]$Report.summary.failed_constraints

            $Record.ProductionDataModified = [bool]$Report.summary.production_data_modified
        }

        # ----------------------------------------------------
        # Show execution output.
        # ----------------------------------------------------

        Write-Host "`n--- $Month STANDARD OUTPUT ---" -ForegroundColor Cyan

        if (Test-Path -LiteralPath $StdoutPath) {
            Get-Content -LiteralPath $StdoutPath -Tail 35
        }

        Write-Host "`n--- $Month STANDARD ERROR (LAST 15 LINES) ---" -ForegroundColor DarkYellow

        if (Test-Path -LiteralPath $StderrPath) {
            Get-Content -LiteralPath $StderrPath -Tail 15
        }

        # ----------------------------------------------------
        # Validate row reconciliation.
        # ----------------------------------------------------

        $CountsValid = $false

        if ($null -ne $Report) {

            $CalculatedTotal = [long](
                $Record.AcceptedRows + $Record.RejectedRows
            )

            $CountsValid = (
                $Record.TotalRows -eq $ExpectedRows -and
                $CalculatedTotal -eq $ExpectedRows
            )
        }

        # ----------------------------------------------------
        # Validate the contract result.
        # ----------------------------------------------------

        if ($null -eq $Report) {

            $Record.Status = "EXECUTION_ERROR"
            $Record.Error = "No JSON report was produced."

        }
        elseif (-not $CountsValid) {

            $Record.Status = "RECONCILIATION_MISMATCH"
            $Record.Error = "Accepted + rejected rows do not match the monthly source baseline."

        }
        elseif ($Record.ProductionDataModified -ne $false) {

            $Record.Status = "UNEXPECTED_DATA_MODIFICATION"
            $Record.Error = "Production data modification flag was not false."

        }
        elseif (
            $ExitCode -eq 0 -and
            $Report.status -eq "PASS" -and
            $Record.FailedConstraints -eq 0 -and
            $Record.TotalConstraints -eq 32
        ) {

            $Record.Status = "PASS"

        }
        elseif (
            $ExitCode -eq 4 -and
            $Report.status -eq "FAIL"
        ) {

            $Record.Status = "QUALITY_FAIL"
            $Record.Error = "Monthly contract completed with one or more failed constraints."

        }
        else {

            $Record.Status = "EXECUTION_ERROR"
            $Record.Error = "Exit code and report status did not satisfy an expected outcome."

        }

        # ----------------------------------------------------
        # Clean up only this completed application's processes.
        # ----------------------------------------------------

        $Record.ProcessCleanup = Clear-ExactAppProcesses `
            -ApplicationName $AppName `
            -RootProcessId $Process.Id

        Write-Host "[$Month] Process cleanup: $($Record.ProcessCleanup)"

        $Results.Add($Record)

        if ($Record.ProcessCleanup -eq "REMAINING") {
            $FatalError = "Leftover processes remain for $Month. Batch stopped."
            break
        }

        if ($Record.Status -in @(
            "EXECUTION_ERROR",
            "RECONCILIATION_MISMATCH",
            "UNEXPECTED_DATA_MODIFICATION"
        )) {
            $FatalError = "$Month did not satisfy execution acceptance."
            break
        }

        if ($Record.Status -eq "PASS") {
            Write-Host "`n[$Month] DEEQU CONTRACT PASS" -ForegroundColor Green
        }
        elseif ($Record.Status -eq "QUALITY_FAIL") {
            Write-Warning "[$Month] Contract completed, but quality constraints failed. Continuing with the next month."
        }
    }
    catch {

        $Record.Status = "EXECUTION_ERROR"
        $Record.Error = $_.Exception.Message

        if ($null -ne $Process) {
            try {
                $Process.Refresh()

                if ($Process.HasExited) {
                    $Record.ProcessCleanup = Clear-ExactAppProcesses `
                        -ApplicationName $AppName `
                        -RootProcessId $Process.Id
                }
                else {
                    $Record.ProcessCleanup = "PROCESS_STILL_RUNNING"
                }
            }
            catch {
                $Record.ProcessCleanup = "CLEANUP_INSPECTION_ERROR"
            }
        }

        $Record.ElapsedSeconds = [math]::Round(
            ((Get-Date) - $StartedAt).TotalSeconds,
            1
        )

        $Results.Add($Record)

        $FatalError = "$Month execution error: $($_.Exception.Message)"

        break
    }
}

# ============================================================
# ANNUAL RECONCILIATION
# ============================================================

$ResultArray = @($Results.ToArray())

$CompletedMonths = @(
    $ResultArray |
        Where-Object {
            $_.Status -in @("PASS", "QUALITY_FAIL")
        }
)

$PassMonths = @(
    $ResultArray |
        Where-Object {
            $_.Status -eq "PASS"
        }
)

$QualityFailMonths = @(
    $ResultArray |
        Where-Object {
            $_.Status -eq "QUALITY_FAIL"
        }
)

$RemainingAccepted = [long]0
$RemainingRejected = [long]0
$RemainingTotal = [long]0

foreach ($Item in $CompletedMonths) {
    $RemainingAccepted += [long]$Item.AcceptedRows
    $RemainingRejected += [long]$Item.RejectedRows
    $RemainingTotal += [long]$Item.TotalRows
}

$AnnualAccepted = $JanuaryAccepted + $RemainingAccepted
$AnnualRejected = $JanuaryRejected + $RemainingRejected
$AnnualTotal = $JanuaryTotal + $RemainingTotal

$AllMonthsRecorded = ($CompletedMonths.Count -eq 11)

$AnnualReconciled = (
    $AllMonthsRecorded -and
    $AnnualAccepted -eq $ExpectedAnnualAccepted -and
    $AnnualRejected -eq $ExpectedAnnualRejected -and
    $AnnualTotal -eq $ExpectedAnnualTotal
)

# ============================================================
# FINAL BATCH STATUS
# ============================================================

if ($FatalError) {
    $BatchStatus = "INCOMPLETE"
}
elseif ($CompletedMonths.Count -ne 11) {
    $BatchStatus = "INCOMPLETE"
}
elseif (-not $AnnualReconciled) {
    $BatchStatus = "ANNUAL_RECONCILIATION_MISMATCH"
}
elseif ($QualityFailMonths.Count -gt 0) {
    $BatchStatus = "COMPLETED_WITH_QUALITY_FAILURES"
}
else {
    $BatchStatus = "PASS"
}

$FinishedAt = Get-Date

$Summary = [ordered]@{
    project = "NYC Urban Mobility & City Services Intelligence"
    batch_run_id = $BatchRunId
    started_at_local = $BatchStartedAt
    finished_at_local = $FinishedAt.ToString("o")
    status = $BatchStatus
    months_planned = 11
    months_completed = $CompletedMonths.Count
    months_passed = $PassMonths.Count
    months_with_quality_failures = $QualityFailMonths.Count
    fatal_error = $FatalError
    production_data_modified = $false
    january_baseline = [ordered]@{
        accepted_rows = $JanuaryAccepted
        rejected_rows = $JanuaryRejected
        total_rows = $JanuaryTotal
        status = "PASS"
        report = "reports/spark/deequ/deequ_quality_contract_2024-01_20261223_165451_444.json"
    }
    remaining_period = [ordered]@{
        accepted_rows = $RemainingAccepted
        rejected_rows = $RemainingRejected
        total_rows = $RemainingTotal
    }
    annual_reconciliation = [ordered]@{
        accepted_rows = $AnnualAccepted
        expected_accepted_rows = $ExpectedAnnualAccepted
        rejected_rows = $AnnualRejected
        expected_rejected_rows = $ExpectedAnnualRejected
        total_rows = $AnnualTotal
        expected_total_rows = $ExpectedAnnualTotal
        passed = $AnnualReconciled
    }
    results = $ResultArray
}

# ============================================================
# SAVE BATCH SUMMARY
# ============================================================

$SummaryJsonText = $Summary | ConvertTo-Json -Depth 10

[System.IO.File]::WriteAllText(
    $SummaryJson,
    $SummaryJsonText,
    [System.Text.UTF8Encoding]::new($false)
)

if ($ResultArray.Count -gt 0) {
    $ResultArray |
        Export-Csv `
            -LiteralPath $SummaryCsv `
            -NoTypeInformation `
            -Encoding UTF8
}

# ============================================================
# FINAL DISPLAY
# ============================================================

Write-Host "`n============================================================" -ForegroundColor Cyan
Write-Host "DEEQU REMAINING MONTHS SUMMARY"
Write-Host "============================================================" -ForegroundColor Cyan

if ($ResultArray.Count -gt 0) {
    $ResultArray |
        Select-Object Month, Status, AcceptedRows, RejectedRows, TotalRows, TotalConstraints, FailedConstraints, ProcessCleanup |
        Format-Table -AutoSize
}

Write-Host "`n=== ANNUAL RECONCILIATION ===" -ForegroundColor Cyan

[PSCustomObject]@{
    AcceptedRows = $AnnualAccepted
    ExpectedAccepted = $ExpectedAnnualAccepted
    RejectedRows = $AnnualRejected
    ExpectedRejected = $ExpectedAnnualRejected
    TotalRows = $AnnualTotal
    ExpectedTotal = $ExpectedAnnualTotal
    Reconciled = $AnnualReconciled
    JanuaryRerun = $false
} | Format-List

Write-Host "Batch status:" $BatchStatus
Write-Host "JSON summary:" $SummaryJson
Write-Host "CSV summary:" $SummaryCsv

if ($FatalError) {
    Write-Warning $FatalError
}

if ($BatchStatus -eq "PASS") {
    Write-Host "`nALL 12 MONTHS DEEQU QUALITY CONTRACTS: PASS" -ForegroundColor Green
    exit 0
}
elseif ($BatchStatus -eq "COMPLETED_WITH_QUALITY_FAILURES") {
    Write-Warning "All months executed, but some monthly quality constraints failed."
    exit 4
}
else {
    Write-Warning "Batch did not complete successfully. Inspect the per-month reports and logs."
    exit 10
}