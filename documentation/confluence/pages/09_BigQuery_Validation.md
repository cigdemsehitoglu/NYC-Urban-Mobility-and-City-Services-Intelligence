# BigQuery Validation

## Environment

- GCP project: `nyc-mobility-intel-2026`
- Location: `europe-west6`
- Datasets: `dbt_staging`, `dbt_intermediate`, `dbt_marts`
- dbt Core: 1.12.8
- BigQuery adapter: 1.12.5

## 2026-12-23 validation result

- `dbt debug`: PASS
- `dbt compile`: PASS
- Tests: **35/35 PASS**
- Stored test failures: 0
- Mart row counts: 91 / 545 / 261
- Custom Q2 warehouse mart row-count assertion: PASS
- `dbt run` / `dbt build`: not executed in this validation run
- No warehouse model writes were performed by this test-validation execution.

Evidence: `reports/warehouse_validation/bigquery/20261223T183736Z/bigquery_validation_summary.json`.

## Questions answered

- Did dbt connect and compile against the BigQuery target?
- How many tests passed?
- Were any failure rows stored?
- Do the mart row counts match expected contracts?
- Was this a read/test validation or a model build?

## Evidence boundary

35/35 is the actual test result for the stated validation. It is not proof of an additional `dbt run` or `dbt build` in that same execution.
