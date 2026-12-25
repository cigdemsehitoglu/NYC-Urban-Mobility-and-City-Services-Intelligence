# dbt and BigQuery Validation

## dbt project

14 models: 7 staging, 4 intermediate, 3 marts. Seven declared sources. The dbt project uses separate target profiles to avoid replacing the default local DuckDB profile.

## BigQuery target

- GCP project: `nyc-mobility-intel-2026`
- Location: `europe-west6`
- Datasets: `dbt_staging`, `dbt_intermediate`, `dbt_marts`
- dbt Core: 1.12.8; BigQuery adapter: 1.12.5

## 2026-12-23 result

- `dbt debug`: PASS
- `dbt compile`: PASS
- Tests: **35/35 PASS**
- Stored test failures: 0
- Mart row counts: 91 / 545 / 261
- No `dbt run` or `dbt build` in this validation execution; no warehouse writes by that validation.

Evidence: `reports\warehouse_validation\bigquery\20261223T183736Z\bigquery_validation_summary.json`.

A historical BigQuery manifest records an earlier execution context on 2026-12-22. Do not conflate that historic artifact with the 2026-12-23 test-only validation.
