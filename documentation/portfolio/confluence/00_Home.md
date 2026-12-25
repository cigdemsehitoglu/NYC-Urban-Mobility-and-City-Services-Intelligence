# NYC Urban Mobility & City Services Intelligence

## Project overview

A reproducible 2024 NYC mobility data platform covering Yellow Taxi source ingestion, DuckDB/Spark Silver transformations, annual TLC Gold, Q2 integrated city-services/weather Gold, statistical analytics, dbt modeling, and comparative warehouse validation.

## Delivery status

- Annual TLC Gold: complete; independent post-build validation 44/44 PASS.
- Silver: DuckDB/Spark counts reconciled; Spark monthly validation 12/12.
- Deequ: annual monthly quality contracts 12/12 PASS, 384 constraint applications, 0 failures.
- R Analytics and Advanced R Analytics: completed; observational limitations documented.
- dbt / BigQuery: 35/35 tests PASS; three mart row counts 91/545/261.
- Snowflake: key-pair authentication PASS and local dbt parse PASS; warehouse dbt execution pending.
- Power BI: final phase planned, not yet implemented.

## Page map

- [Architecture and Data Lineage](01_Architecture_and_Lineage.md)
- [Data Quality and Gold Models](02_Data_Quality_and_Gold.md)
- [Analytics and Statistical Findings](03_Analytics_and_Findings.md)
- [dbt and BigQuery Validation](04_dbt_and_BigQuery.md)
- [Snowflake Status and Next Steps](05_Snowflake_Status.md)
- [Governance and Limitations](06_Governance_and_Limitations.md)
- [Power BI Handoff](07_Power_BI_Handoff.md)

## Evidence principle

Every platform claim is limited to the operation actually evidenced. BigQuery completed dbt debug, compile, and 35 tests. Snowflake completed key-pair connection and local parse only. Neither a Snowflake build nor a Power BI dashboard is claimed here.
