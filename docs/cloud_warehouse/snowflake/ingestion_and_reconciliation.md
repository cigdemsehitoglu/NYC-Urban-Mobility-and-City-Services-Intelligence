# Snowflake Ingestion and Reconciliation Plan

## Objective

Load the seven validated local Gold Parquet datasets into `NYC_MOBILITY.LANDING` with repeatable, auditable behavior. This plan is not evidence that the load has already occurred.

## Input inventory

Expected source totals: 7 files, 22,285 rows, 49 columns in aggregate. The reported aggregate file size is approximately 0.2789 MB.

## Planned target tables

| Parquet source | Snowflake table | Expected rows |
|---|---|---:|
| `dim_date.parquet` | `LANDING.DIM_DATE` | 91 |
| `dim_zone.parquet` | `LANDING.DIM_ZONE` | 265 |
| `dim_borough.parquet` | `LANDING.DIM_BOROUGH` | 6 |
| `fact_tlc_daily.parquet` | `LANDING.FACT_TLC_DAILY` | 91 |
| `fact_tlc_zone_daily.parquet` | `LANDING.FACT_TLC_ZONE_DAILY` | 21,196 |
| `fact_311_daily_borough.parquet` | `LANDING.FACT_311_DAILY_BOROUGH` | 545 |
| `fact_weather_daily.parquet` | `LANDING.FACT_WEATHER_DAILY` | 91 |

## Ingestion design requirements

1. Keep credentials outside the repository, preferably in environment variables or an approved local credential store.
2. Use a dedicated ingestion identity/role rather than reusing ACCOUNTADMIN for routine file loading.
3. Record the source path relative to the repository, source SHA-256, source byte size and source row count.
4. Use deterministic table names and explicit target schemas.
5. Make rerun behavior explicit: replace/refresh only the intended source table, and never silently append duplicate snapshots.
6. Capture load query identifiers and Snowflake load results.
7. Reconcile expected and actual row counts before marking a source as loaded.
8. Capture per-column null counts and selected aggregate checks.
9. Write an audit record with status `SUCCESS` only after all validations pass.
10. Suspend the project warehouse when the workload is complete.

## Reconciliation checks

| Check | Expected behavior |
|---|---|
| File presence | All 7 expected files exist |
| Source row counts | Match the validated local inventory |
| Target row counts | Exactly match source row counts |
| Column names | Match source fields under approved case policy |
| Data types | Match the approved Arrow-to-Snowflake mapping |
| Null counts | Reconcile per column |
| Numeric summaries | Min/max/sum/average reconcile within documented floating-point tolerance |
| Key coverage | Date and dimension keys meet documented expectations |
| Idempotency | Re-running the ingestion does not create duplicate rows |

## Evidence to add after execution

- Updated `evidence/source_inventory.csv` with all seven SHA-256 hashes and individual byte sizes.
- Per-table load result: status, source rows, target rows, query ID and load timestamp.
- Per-table schema reconciliation output.
- Audit table DDL and sample run records.
- Failure/retry test results.

## Status

`PENDING` — no source table load has been confirmed in the current implementation snapshot.
