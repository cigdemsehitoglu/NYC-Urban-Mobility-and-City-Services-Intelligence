# NYC TLC Incremental Pipeline Monitoring Report

- Generated at (UTC): `2026-12-20T17:29:55.981202+00:00`
- Pipeline: `NYC TLC Yellow Taxi Incremental Silver ETL`
- Pipeline version: `1.0.0`
- Monitoring status: **PASS**

## Current Silver manifest totals

| Metric | Value |
|---|---:|
| Input records | 41,169,720 |
| Accepted records | 41,155,980 |
| Rejected records | 13,740 |
| Acceptance rate | 99.9666% |
| Rejection rate | 0.0334% |
| Monthly manifest entries | 12 |
| Monthly checks passed | 12 |
| Monthly checks failed | 0 |

## Run history

| Run ID | Status | Duration (s) | Success | Skipped | Failures |
|---|---|---:|---:|---:|---:|
| `20261220T163705Z_fe6cf142` | SUCCESS | 116.939 | 12 | 0 | 0 |
| `20261220T164059Z_219992a4` | SUCCESS | 0.841 | 0 | 12 | 0 |

## Data quality profile

### Accepted record quality status

| Status | Records |
|---|---:|
| CLEAN | 36,007,650 |
| HIGH_PRIORITY_REVIEW | 1,022 |
| REVIEW | 5,147,308 |

### Rejected record reasons

| Reject reason | Records |
|---|---:|
| DURATION_OVER_24_HOURS | 230 |
| INVALID_TIME_ORDER | 13,510 |

## Parquet and manifest validation

- Parquet files checked: 24
- Parquet files passed: 24
- Parquet files failed: 0
- Manifest validation flags passed: 48
- Manifest validation flags failed: 0

## Issues requiring review

- No monthly manifest or Parquet validation issues detected.

## Interpretation notes

- Run history is derived from `run_log.jsonl`; current monthly file state is derived from `manifest.json`.
- Accepted and rejected Parquet row counts are checked against the corresponding manifest values.
- A skipped month is not a failed month: it indicates an unchanged source checksum and reusable prior outputs.
- Source files, manifest, and run log are read-only inputs to this monitoring process.
- This report is an operational snapshot, not a claim of business or causal interpretation.
