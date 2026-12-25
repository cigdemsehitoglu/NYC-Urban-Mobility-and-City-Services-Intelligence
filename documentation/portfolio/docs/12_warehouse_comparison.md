# Warehouse Comparison and Evidence Matrix

## Why two warehouse targets are present

The project uses a comparative warehouse strategy: **Snowflake is the intended primary target** and **BigQuery is the comparative validation target**. The goal is to show how the dbt project can be configured and validated across warehouse adapters while being precise about the level of completed execution on each platform.

## Target comparison

| Dimension | BigQuery | Snowflake |
|---|---|---|
| Intended role | Comparative warehouse validation | Intended primary warehouse target |
| Account/project | `nyc-mobility-intel-2026` | `WKMIPQT-ZK38613` |
| Region/location | `europe-west6` | AWS `eu-central-2` account endpoint (account context verified) |
| Database / datasets | Datasets `dbt_staging`, `dbt_intermediate`, `dbt_marts` | Database `NYC_MOBILITY`; schemas `DBT_STAGING`, `DBT_INTERMEDIATE`, `DBT_MARTS` intended |
| dbt Core | 1.12.8 | 1.12.8 |
| Adapter | 1.12.5 | 1.12.6 |
| Authentication | ADC | Role-scoped key pair |
| Connection/debug evidence | `dbt debug` PASS | Dedicated connection script PASS; `dbt debug` not completed |
| Local parsing/compile | `dbt compile` PASS | `dbt parse` PASS; `dbt compile` not executed |
| Tests | 35/35 PASS | Not executed |
| Expected mart row counts | 91 / 545 / 261 verified | Same expected counts are project contracts; Snowflake objects not verified by a Snowflake query |
| `dbt run`/`dbt build` in the 2026-12-23 validation | Not executed | Not executed |
| Warehouse writes in the 2026-12-23 validation | None | None |
| Cost boundary | Query charges depend on billing/bytes processed | Profile config includes `COMPUTE_WH`; compute cost can apply when warehouse-backed statements run |

## What was actually done on BigQuery

1. A dedicated project profile was created under `config\dbt\bigquery\profiles.yml`; the default DuckDB profile remained unchanged.
2. `dbt debug` passed.
3. `dbt compile` passed.
4. All 35 tests passed; stored test failures were zero.
5. The custom mart row-count assertion passed for the 91-, 545-, and 261-row marts.
6. No `dbt run` or `dbt build` was invoked in that validation execution.

Primary evidence: `reports\warehouse_validation\bigquery\20261223T183736Z\bigquery_validation_summary.json`.

## What was actually done on Snowflake

1. A role-scoped key pair named `NYC_DBT_LOCAL_KEY` was registered and shown as active for `NYC_DBT_ROLE`.
2. The dedicated connection-only script authenticated successfully against `WKMIPQT-ZK38613`.
3. The connection-only script supplied no warehouse, executed zero SQL statements, and requested no warehouse start.
4. The dbt Snowflake adapter was registered during a local `dbt parse` from the correct `dbt\` project directory; parse passed.
5. Snowflake `dbt debug`, `dbt compile`, `dbt test`, `dbt run`, and `dbt build` remain uncompleted.

## Safe next validation sequence

1. Review the Snowflake profile and confirm whether the configured `COMPUTE_WH` may be started.
2. Confirm the expected dbt relation inventory in `NYC_MOBILITY` before querying model tables.
3. Obtain explicit cost approval for any warehouse-backed command.
4. Run the smallest approved connection/metadata checks first.
5. If model relations exist, run targeted read-only mart row-count checks and save query IDs/results.
6. Only then consider dbt tests or builds; retain separate run IDs, logs, and cost evidence.

## Portfolio summary

The project has a fully tested BigQuery dbt validation result and a verified Snowflake authentication + local parse result. This is a meaningful cross-warehouse setup and validation demonstration, but it is not an equal-depth transformation execution on both platforms yet.
