# Runbook and Reproducibility

## Operating rules

- Run commands from the project root unless the command explicitly sets `--project-dir dbt`.
- Activate the project's Python 3.12.16 virtual environment when Python/dbt tooling is required.
- Use Windows PowerShell 5.1-compatible scripts; do not assume PowerShell 7-only syntax.
- Keep source data, accepted/rejected Silver, Gold outputs, report snapshots, and target-specific dbt artifacts separate.
- Do not rerun completed expensive validations without a specific gap or changed input/rule.
- Do not run `dbt run`, `dbt build`, or warehouse-backed `dbt test` unless compute usage is intentionally approved.

## Known project runtime

- Python: 3.12.16 in `.venv`
- dbt Core: 1.12.8
- dbt BigQuery adapter: 1.12.5
- dbt Snowflake adapter: 1.12.6
- Spark validation environment: PySpark 4.1.4 / Deequ 2.0.18-spark-4.1 in the verified Deequ runner environment
- R: 4.6.2 (Base R analytics run)

These versions describe recorded runs and may change; refresh them in evidence when dependencies change.

## Evidence paths

| Evidence | Path |
|---|---|
| BigQuery validation summary | `reports\warehouse_validation\bigquery\20261223T183736Z\bigquery_validation_summary.json` |
| Annual Gold post-build validation | `reports\gold\annual_tlc_gold_postbuild_validation_20261223T172450Z\postbuild_validation.json` |
| Base R Analytics report | `reports\r_analytics\2024\20261223T175147064Z` |
| Advanced R Analytics report | `reports\r_analytics\advanced\2024\20261223T180224389Z` |
| Deequ monthly reports | `reports\spark\deequ\` (use the batch/run summary in that folder) |
| Annual Gold model contracts | `data\gold\tlc_annual_2024_v1\` |
| BigQuery dedicated profile | `config\dbt\bigquery\profiles.yml` |
| Snowflake dedicated profile | `config\dbt\snowflake_keypair\profiles.yml` |

## Revalidation triggers

Re-run only the affected validation if one of these changes:

- Bronze source file or source manifest changes.
- Silver transformation logic or reject-reason contract changes.
- Annual pickup-date scope or Gold aggregation logic changes.
- A dbt model, source, macro, schema test, or warehouse adapter configuration changes.
- A warehouse object is rebuilt or its row count changes.
- R input snapshot or statistical specification changes.

## Safe documentation installation

The supplied installer writes only to `documentation\portfolio\` and refuses to overwrite existing files unless `-Force` is provided. Existing destination contents are backed up before a forced replacement.
