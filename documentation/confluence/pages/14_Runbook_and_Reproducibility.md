# Runbook and Reproducibility

## Project root

`E:\Projects\NYC Urban Mobility & City Services Intelligence`

## Working principles

- Use timestamped outputs and preserve earlier run evidence.
- Inspect target paths before writing; avoid overwriting validated datasets.
- Keep secrets outside the repository and never attach them to Jira/Confluence.
- Record software versions, target/profile names, input snapshot, and report path for every validation.
- Distinguish read-only checks from warehouse writes or compute-starting queries.

## Core evidence paths

| Area | Project-relative path |
|---|---|
| Bronze source manifest | `data/bronze/source_manifest.csv` |
| DuckDB Silver | `data/silver/tlc/yellow_trips_2024_incremental_v1` |
| Spark Silver | `data/silver/tlc/yellow_trips_2024_spark_incremental_v1` |
| Annual Gold | `data/gold/tlc_annual_2024_v1` |
| Annual Gold post-build report | `reports/gold/annual_tlc_gold_postbuild_validation_20261223T172450Z/` |
| Deequ reports | `reports/spark/deequ/` |
| Base R report | `reports/r_analytics/2024/20261223T175147064Z/` |
| Advanced R report | `reports/r_analytics/advanced/2024/20261223T180224389Z/` |
| BigQuery validation | `reports/warehouse_validation/bigquery/20261223T183736Z/bigquery_validation_summary.json` |
| Snowflake local parse | `dbt/target/snowflake_keypair_parse_20261223_224817/` |
| Installed portfolio docs | `documentation/portfolio/` |

## Reproduction notes

The paths above are expected from the project snapshot and should be checked against the local machine before a new run. Some outputs are timestamped. Use the latest matching report only after checking run metadata and hashes; do not infer a report's contents from its folder name alone.

## Safe warehouse operations

- BigQuery 2026-12-23 validation was `debug + compile + test`, with no dbt run/build in that execution.
- Snowflake connection-only test executed zero SQL and did not request a warehouse start; local parse does not execute remote SQL.
- Snowflake profile uses `COMPUTE_WH`; any future query path must go through cost review.
