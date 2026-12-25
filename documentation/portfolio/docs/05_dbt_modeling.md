# dbt Modeling and Warehouse Portability

## Project structure

The dbt project is under the repository's `dbt\` directory. The project contains:

- 7 staging models
- 4 intermediate models
- 3 mart models
- 14 models total
- 7 declared sources
- 566 macros (as recorded during BigQuery validation)
- 34 baseline tests in the project, plus one additional BigQuery warehouse mart row-count check in the 2026-12-23 validation run

## Mart outputs and expected row counts

| Mart | Expected rows | Grain / purpose |
|---|---:|---|
| `mart_daily_mobility_weather` | 91 | Q2 daily mobility and weather alignment |
| `mart_borough_311_service` | 545 | Q2 daily borough 311 service aggregate |
| `mart_zone_activity_quarterly` | 261 | Q2 quarterly zone activity |

These are Q2 outputs. Do not imply that the 311/weather marts cover all 12 months of 2024.

## BigQuery target

BigQuery uses project `nyc-mobility-intel-2026`, location `europe-west6`, and datasets:

- `dbt_staging`
- `dbt_intermediate`
- `dbt_marts`

The 2026-12-23 validation used a separate profile at `config\dbt\bigquery\profiles.yml`; the default user profile was not replaced.

## Snowflake target

Snowflake account identifier: `WKMIPQT-ZK38613`. The selected project database is `NYC_MOBILITY`; intended dbt schemas are `DBT_STAGING`, `DBT_INTERMEDIATE`, and `DBT_MARTS`. The dedicated profile is stored at `config\dbt\snowflake_keypair\profiles.yml` and uses key-pair authentication scoped to `NYC_DBT_ROLE`.

The current profile includes `COMPUTE_WH`. Running dbt tests or other query-generating commands may start the warehouse and incur compute cost. The portfolio should record actual execution evidence before describing Snowflake as a completed transformation target.

## Cross-warehouse strategy

Snowflake is the intended primary warehouse target; BigQuery is the comparative validation target. This is a design/portfolio direction, not a claim that both platforms received identical completed production builds. The current evidence is asymmetric and is described in the following warehouse-specific pages.
