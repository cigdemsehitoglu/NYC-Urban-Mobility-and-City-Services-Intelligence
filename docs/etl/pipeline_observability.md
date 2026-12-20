# Pipeline Observability & Run Monitoring

## 1. Purpose

This document describes the operational monitoring implemented for the NYC TLC Yellow Taxi incremental Silver ETL pipeline. It records how run history, monthly processing state, Parquet outputs, and manifest validation are inspected without modifying the pipeline's source data or operational state.

The monitoring output is an operational snapshot. It is not a business interpretation, a causal analysis, or evidence of taxi demand trends.

## 2. Scope

**In scope**

- TLC Yellow Taxi monthly Parquet sources for January–December 2024.
- The DuckDB-based incremental Silver ETL pipeline, version `1.0.0`.
- SHA-256-based source change detection and idempotent reruns.
- Monthly accepted and rejected Parquet partitions.
- The ETL manifest and JSONL run log.
- Monitoring reports generated from those operational records.

**Out of scope**

- NYC 311 and NOAA integration. Those sources remain part of the separate Q2 2024 multi-source analysis scope.
- Airflow orchestration, Snowflake, BigQuery, GitHub Actions, and external monitoring services. These are not represented as implemented by this document.
- Business or causal conclusions about mobility, service demand, or weather.

## 3. Implemented components and locations

| Component | Project path | Role |
|---|---|---|
| Incremental ETL | `scripts/etl/tlc_incremental_pipeline.py` | Processes monthly TLC source files and writes versioned Silver partitions. |
| Isolated recovery tests | `scripts/etl/test_tlc_incremental_pipeline.py` | Exercises initial load, unchanged-source skip, changed-source reprocessing, controlled failure, retry, and post-recovery idempotency in a temporary test environment. |
| Monitoring generator | `scripts/monitoring/generate_pipeline_monitoring.py` | Reads the manifest and run log, validates output files, and writes monitoring reports. |
| Silver output | `data/silver/tlc/yellow_trips_2024_incremental_v1/` | Stores the manifest, run log, staging area, and versioned monthly partitions. |
| Manifest | `data/silver/tlc/yellow_trips_2024_incremental_v1/manifest.json` | Stores current monthly source and output state, counts, checksums, quality summaries, and validation flags. |
| Run log | `data/silver/tlc/yellow_trips_2024_incremental_v1/runs/run_log.jsonl` | Append-only event history for pipeline runs and monthly file processing. |
| Monitoring reports | `reports/monitoring/` | Stores timestamped monitoring report folders. |

## 4. Processing and partition design

The pipeline discovers monthly files matching `yellow_tripdata_YYYY-MM.parquet` under:

`data/bronze/tlc/yellow_tripdata_2024_raw/`

Each month is processed independently. The pipeline records a SHA-256 checksum and a schema fingerprint. When the source checksum, pipeline version, and schema fingerprint match the prior successful manifest entry and the referenced outputs exist, the month is skipped rather than processed again.

Monthly outputs are stored in versioned directories beneath:

`data/silver/tlc/yellow_trips_2024_incremental_v1/partitions/`

The manifest contains the exact accepted and rejected output paths. Consumers and monitoring code should resolve those paths from the manifest rather than assume fixed `accepted/` or `rejected/` subdirectories.

The manifest is updated atomically. Previous successful partitions are retained when a changed source is processed into a new version.

## 5. Run-log event model

The production run log inspected for the monitoring snapshot contained these event types:

| Event | Meaning |
|---|---|
| `RUN_STARTED` | A pipeline run started and recorded the discovered source-file count and source directory. |
| `RUN_COMPLETED` | A run ended with a status, totals, and failure details. |
| `FILE_STARTED` | Processing started for a monthly source file. |
| `FILE_SUCCESS` | A monthly file completed and recorded input, accepted, and rejected counts, output paths, and validation results. |
| `SKIPPED_UNCHANGED` | A monthly source was skipped because its checksum was unchanged and prior outputs were available. |

A skipped month is not a failed month. It is the expected idempotent behavior when the source has not changed.

The staging-cleanup and recovery tests also exercise cleanup-event logging in an isolated temporary environment. Those test events should not be mistaken for events in the historical production run log unless they are explicitly present there.

## 6. Monitoring outputs

The monitoring generator writes a timestamped folder under `reports/monitoring/`. The inspected run produced:

`reports/monitoring/monitoring_20261220T172955Z_d36b48b2/`

The generated report set is:

| File | Contents |
|---|---|
| `run_summary.csv` | One row per pipeline run. |
| `file_processing_summary.csv` | Monthly file processing and output counts. |
| `event_summary.csv` | Counts grouped by run-log event type. |
| `pipeline_metrics.json` | Machine-readable aggregate monitoring metrics and validation results. |
| `pipeline_monitoring_report.md` | Human-readable operational report, interpretation notes, and issues requiring review. |

Each monitoring execution should create a new timestamped report folder so previous snapshots are preserved.

## 7. Verified monitoring snapshot

The monitoring execution completed with status `PASS` and reported:

| Metric | Verified result |
|---|---:|
| Pipeline runs summarized | 2 |
| Monthly manifest entries | 12 |
| Parquet files checked | 24 |
| Parquet files passed | 24 |
| Parquet files failed | 0 |
| Manifest validation flags passed | 48 |
| Manifest validation flags failed | 0 |
| Input records | 41,169,720 |
| Accepted records | 41,155,980 |
| Rejected records | 13,740 |

The two run-completion records were both `SUCCESS`:

| Run ID | Input | Accepted | Rejected | Processed successfully | Skipped unchanged |
|---|---:|---:|---:|---:|---:|
| `20261220T163705Z_fe6cf142` | 41,169,720 | 41,155,980 | 13,740 | 12 | 0 |
| `20261220T164059Z_219992a4` | 41,169,720 | 41,155,980 | 13,740 | 0 | 12 |

The first run processed all 12 monthly files. The second run skipped all 12 because their source checksums were unchanged and prior outputs were available.

## 8. Data-quality and partition checks

The monitoring generator reads the current manifest and checks that monthly accepted and rejected outputs exist, can be read as Parquet, and have row counts matching the manifest. It also evaluates the manifest's recorded validation flags.

The verified snapshot found no monthly manifest or Parquet validation issues.

The ETL's accepted/rejected record balance is:

`input_records = accepted_records + rejected_records`

For the complete 2024 source set:

`41,169,720 = 41,155,980 + 13,740`

The monthly quality classifications and rejection reasons are retained in the manifest as operational profiling fields. Their thresholds are project-defined review rules and should not be interpreted as official TLC invalidity criteria.

## 9. Failure, retry, and staging-cleanup evidence

The isolated six-scenario test suite covers:

1. Initial load.
2. Idempotent rerun with an unchanged source.
3. Reprocessing after a source change.
4. Controlled schema failure.
5. Retry after correcting the test source.
6. Idempotency after recovery.

The latest test result was `INCREMENTAL FAILURE / RECOVERY TESTS: PASS`. It reported:

- `Orphan staging directories after simulated failure: 0`.
- `Previous successful partition preserved: True`.
- `All test files isolated in temporary directory: True`.

These are isolated test results; the intentionally failing schema case is not a production pipeline failure. The active pipeline was compiled after applying the staging-cleanup v3 patch.

## 10. How to run monitoring

From the project root in the activated Windows PowerShell environment:

```powershell
& ".\.venv\Scripts\python.exe" ".\scripts\monitoring\generate_pipeline_monitoring.py"
```

The generator reads the existing manifest, run log, and referenced Parquet outputs. It writes a new timestamped report directory under `reports/monitoring/`.

To rerun the isolated recovery tests:

```powershell
& ".\.venv\Scripts\python.exe" ".\scripts\etl\test_tlc_incremental_pipeline.py"
```

The test suite uses temporary test data. It should not be used as a substitute for monitoring the production Silver partitions.

## 11. Operational safeguards

- Treat Bronze source files, the current manifest, run log, and completed Silver partitions as inputs to monitoring; do not edit them manually as part of report generation.
- Do not infer partition paths from directory names. Resolve paths through `manifest.json`.
- Do not treat `SKIPPED_UNCHANGED` as a failure.
- Preserve timestamped monitoring report folders rather than overwriting prior snapshots.
- Keep test data isolated from the production Bronze and Silver directories.
- Do not claim that retry, orchestration, alerting, or cloud deployment is automated beyond the behavior explicitly tested in the local pipeline.

## 12. Current limitations and next steps

The current observability implementation is a local, file-based monitoring process. It generates reports on demand; it is not a continuously running monitoring service and does not send external alerts.

Potential next steps, not yet implemented, include:

- Airflow DAG orchestration and scheduled monitoring.
- Centralized execution metadata and alerting.
- CI execution of unit and integration tests.
- Cloud warehouse operational monitoring after the Snowflake implementation.

The 2024 TLC annual pipeline remains separate from the Q2 2024 integrated TLC + NYC 311 + NOAA analysis. Reports from this TLC monitoring process must not be presented as validation of the multi-source Q2 data model.
