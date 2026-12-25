# BigQuery — Warehouse Validation Record

**Status: Validation completed — 2026-12-23**

## Environment

| Setting | Value |
|---|---|
| GCP project | `nyc-mobility-intel-2026` |
| Location | `europe-west6` |
| dbt adapter | `bigquery` 1.12.5 |
| dbt Core | 1.12.8 |
| Datasets | `dbt_staging`, `dbt_intermediate`, `dbt_marts` |
| Profile file | `config\dbt\bigquery\profiles.yml` |

A historical dbt manifest records a BigQuery execution context dated 2026-12-22 18:03:05 UTC, with 14 models mapped into the three datasets. The default user-level dbt profile was kept unchanged; a separate project profile was used for the validation.

## 2026-12-23 validation results

| Check | Result |
|---|---|
| `dbt debug` | PASS |
| `dbt compile` | PASS |
| dbt tests | **35/35 PASS** |
| Models represented | 14 |
| Declared sources | 7 |
| Macros registered | 566 |
| Stored test failures (`store_failures=true`) | 0 |
| Custom Q2 mart row-count assertion | PASS |
| Warehouse mart row counts | 91 / 545 / 261 |
| `dbt run` / `dbt build` during this validation | Not executed |
| Warehouse writes during this validation | None |

The 35th test is the additional warehouse mart row-count assertion; it does not replace or invalidate the original 34 dbt tests.

## Report evidence

`reports\warehouse_validation\bigquery\20261223T183736Z\bigquery_validation_summary.json`

Use this report as the primary run-level evidence. Preserve the generated target artifacts and logs that accompany it.

## Interpretation

BigQuery has the strongest completed warehouse-validation evidence in the current project: connection/debug, compilation, and full test execution all passed. This validation did not rebuild models because `dbt run` and `dbt build` were intentionally not invoked. The result confirms testability of the current warehouse objects and mart row-count expectations at the time of the run; it does not assert that a fresh build occurred during the same validation session.

## Cost and operational note

BigQuery query execution can incur usage charges depending on billing configuration, processed data, and free-tier eligibility. The project does not record a verified invoice/cost amount for this validation, so do not claim a specific cost or that it was free.
