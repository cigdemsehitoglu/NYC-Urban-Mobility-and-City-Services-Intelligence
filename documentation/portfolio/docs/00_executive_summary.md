# Executive Summary

## Project purpose

NYC Urban Mobility & City Services Intelligence is a reproducible data-engineering and analytics portfolio project built around 2024 New York City Yellow Taxi trip data, with supporting 311 service-request and NOAA weather data for a common Q2 analytical window. The project demonstrates source acquisition, raw-data inventory, parallel Silver processing, independent quality validation, annual and quarterly analytical modeling, statistical analysis, and comparative warehouse validation.

The project is deliberately framed as an **observational mobility intelligence platform**, not as a causal-impact study. Taxi activity, 311 requests, and weather may be analyzed together within the supported time window, but correlation is not treated as evidence that one factor caused another.

## Verified delivery snapshot (2026-12-23)

| Area | Verified outcome | Boundary |
|---|---|---|
| 2024 Yellow Taxi Bronze | 12 monthly Parquet files; 41,169,720 input rows | Full-year TLC source scope |
| DuckDB Silver | 41,155,980 accepted; 13,740 rejected | Rejections retained as quality outcomes; do not equate all outliers with invalid source data |
| Spark Silver | 12/12 monthly partitions; same accepted/rejected counts; row-multiset parity and physical Parquet validation passed | Separate Spark implementation; outputs are read-only for downstream stages |
| Annual TLC Gold | 41,155,924 in-scope 2024 trips; 56 out-of-year accepted exceptions retained separately | Four annual fact tables reconcile to the in-scope total |
| Q2 integrated Gold | 7 tables; 22,285 total rows | Q2-only TLC/311/NOAA integration; not an annual 311/weather model |
| Deequ | 12/12 months PASS; 32 constraints per month; 384 applications; 0 failures | Annual Spark quality contract validation |
| dbt / BigQuery | 14 models; 35/35 tests PASS; 3 warehouse mart row counts match | Validation on 2026-12-23; no `dbt run/build` in this validation execution |
| Snowflake | Key-pair authentication PASS; local dbt parse PASS | No Snowflake dbt debug/test/run/build; no SQL or warehouse start in connection check |
| R Analytics | Base R annual descriptive analysis completed | Observational summaries; raw payment codes not fully interpreted |
| Advanced R Analytics | OLS / residual diagnostics / concentration analysis completed | Residual autocorrelation and heteroskedasticity remain important limitations |
| Power BI | Planned | Final portfolio delivery phase; not yet implemented |

## Portfolio narrative

The strongest technical story is the consistency and traceability across independent implementations: DuckDB and Spark Silver counts reconcile; the annual Gold facts reconcile to the same in-scope annual population; Deequ enforces month-level Spark quality contracts; dbt models the Q2 integrated marts; BigQuery has a complete test-validation result; and Snowflake key-pair authentication plus dbt project parsing are demonstrated without implying that Snowflake transformations have been run.

## What the project does not claim

- It does not claim that weather or 311 requests caused changes in taxi demand.
- It does not claim that raw TLC payment codes have been fully decoded in every analysis.
- It does not treat every negative fare or unusual amount as an invalid record by default.
- It does not claim Snowflake model execution or Snowflake dbt tests.
- It does not claim that Power BI dashboards are complete.
