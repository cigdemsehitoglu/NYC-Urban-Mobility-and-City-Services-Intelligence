# Evidence Register

## Purpose

This page identifies the strongest known evidence anchors for portfolio claims. The detailed machine-readable matrix is `metadata/evidence_matrix.csv`. Use the exact local path and timestamped report when validating a claim.

## Evidence summary

| ID | Claim | Evidence path | Boundary |
|---|---|---|---|
| EV-001 | 2024 TLC source inventory | `data/bronze/source_manifest.csv` | Exact acquisition metadata comes from manifest |
| EV-002 | DuckDB Silver populations | `data/silver/tlc/yellow_trips_2024_incremental_v1` | 41,155,980 accepted; 13,740 rejected |
| EV-003 | Spark Silver parity | `data/silver/tlc/yellow_trips_2024_spark_incremental_v1` and Spark reports | 12/12 monthly status; do not rerun without a gap |
| EV-004 | Annual Gold 44/44 | `reports/gold/annual_tlc_gold_postbuild_validation_20261223T172450Z/` | 41,155,924 in-scope plus 56 exceptions |
| EV-005 | Q2 integrated Gold | `data/gold/nyc_mobility_services_q2_2024` | 311/NOAA Q2-only |
| EV-006 | Deequ 12/12 | `reports/spark/deequ/` | 384 applications, zero failures |
| EV-007 | Base R analytics | `reports/r_analytics/2024/20261223T175147064Z/` | Observational; raw payment code limitation |
| EV-008 | Advanced R analytics | `reports/r_analytics/advanced/2024/20261223T180224389Z/` | Autocorrelation and heteroskedasticity remain |
| EV-009 | BigQuery 35/35 | `reports/warehouse_validation/bigquery/20261223T183736Z/bigquery_validation_summary.json` | No run/build in validation execution |
| EV-010 | Snowflake connection | `scripts/warehouse/Test-Snowflake-Keypair-Connection.ps1` and console result | No SQL; no warehouse start requested |
| EV-011 | Snowflake local parse | `dbt/target/snowflake_keypair_parse_20261223_224817/` | Not remote compile/test/build |
| EV-012 | Snowflake remote dbt validation | Not generated | Pending; compute-cost review needed |
| EV-013 | Power BI report | Not generated | Planned, not implemented |
| EV-014 | Jira backlog design | `documentation/portfolio/jira/` | Local draft, not imported |
| EV-015 | Confluence page drafts | `documentation/portfolio/confluence/` | Local drafts, not published |

## Evidence update rule

After each material run, append a new evidence record with:

- unique evidence ID;
- UTC/local timestamp and timezone;
- tool and version;
- target/profile and relevant non-secret settings;
- input snapshot or hash;
- output/report path;
- exact pass/fail/count result;
- scope and limitations;
- reviewer/approval if applicable.

Never overwrite an earlier evidence result to make a later status look continuous. Preserve the history.
