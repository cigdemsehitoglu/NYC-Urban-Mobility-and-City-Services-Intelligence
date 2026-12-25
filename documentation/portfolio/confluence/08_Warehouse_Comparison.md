# BigQuery and Snowflake — Comparative Warehouse Evidence

The project intends Snowflake as the primary warehouse and BigQuery as the comparative validation target. The depth of completed evidence differs and must be represented accurately.

| Validation | BigQuery | Snowflake |
|---|---|---|
| Authentication / connection | `dbt debug` PASS | Key-pair connection check PASS |
| dbt parse | Superseded by compile for this validation | PASS |
| dbt compile | PASS | Not executed |
| dbt tests | 35/35 PASS | Not executed |
| Mart rows | 91 / 545 / 261 verified | Expected contracts only; not queried |
| dbt run/build in 2026-12-23 validation | Not executed | Not executed |
| SQL / warehouse start by connection-only test | Not applicable to this result | 0 SQL; no warehouse start requested |

BigQuery evidence: `reports\warehouse_validation\bigquery\20261223T183736Z\bigquery_validation_summary.json`.

Snowflake evidence: successful key-pair connection output and local parse target at `dbt\target\snowflake_keypair_parse_20261223_224817`.

Snowflake profile specifies `COMPUTE_WH`. Any future query-generating dbt command or count query may start the warehouse and incur compute charges. Do not run the Snowflake mart-count SQL template until compute usage has been explicitly accepted.
