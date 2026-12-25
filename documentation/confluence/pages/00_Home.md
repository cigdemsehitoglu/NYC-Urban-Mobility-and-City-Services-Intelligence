# NYC Urban Mobility & City Services Intelligence

## Project overview

A reproducible 2024 NYC mobility data engineering and analytics portfolio. It processes full-year Yellow Taxi data through Bronze, Silver, and annual Gold layers; adds a separately scoped Q2 2024 311 and NOAA subject area; validates data quality; produces R analytics; models curated outputs in dbt; and compares warehouse validation evidence across BigQuery and Snowflake. Power BI is the planned final presentation layer.

## Current verified delivery snapshot — 2026-12-23

| Workstream | Verified status |
|---|---|
| TLC Bronze | 12 monthly Parquet files; 41,169,720 rows |
| DuckDB Silver | 41,155,980 accepted; 13,740 rejected |
| Spark Silver | Same totals; 12/12 monthly validation; row-multiset parity and physical Parquet checks passed |
| Annual TLC Gold | 41,155,924 in-scope trips; 56 retained out-of-year exceptions; 44/44 independent post-build validation |
| Q2 integrated Gold | 7 tables; 22,285 total rows; 311/NOAA Q2-only |
| Deequ | 12/12 monthly PASS; 384 constraint applications; 0 failures |
| R Analytics | Base R and advanced R diagnostics completed; caveats retained |
| dbt / BigQuery | 14 models; 35/35 tests PASS; marts 91/545/261 |
| Snowflake | Key-pair authentication PASS; local `dbt parse` PASS; warehouse dbt execution pending |
| Power BI | Planned final phase; not implemented |

## Start here

- [Project Overview and Scope](01_Project_Overview_and_Scope.md)
- [Architecture and Data Flow](02_Architecture_and_Data_Flow.md)
- [Source Inventory and Provenance](03_Source_Inventory_and_Provenance.md)
- [Bronze and Silver Engineering](04_Bronze_and_Silver_Engineering.md)
- [Gold Data Products](05_Gold_Data_Products.md)
- [Data Quality and Validation](06_Data_Quality_and_Validation.md)
- [R Analytics and Findings](07_R_Analytics_and_Findings.md)
- [dbt Model Layer](08_dbt_Model_Layer.md)
- [BigQuery Validation](09_BigQuery_Validation.md)
- [Snowflake Status and Cost Gate](10_Snowflake_Status_and_Cost_Gate.md)
- [Warehouse Comparison](11_Warehouse_Comparison.md)
- [Governance, Risks, and Decisions](12_Governance_Risks_and_Decisions.md)
- [Power BI Handoff](13_Power_BI_Handoff.md)
- [Runbook and Reproducibility](14_Runbook_and_Reproducibility.md)
- [Evidence Register](15_Evidence_Register.md)

## Evidence principle

A page may only claim what its evidence proves. BigQuery test success is not a model build. Snowflake authentication and local parse are not warehouse model execution. Prepared Jira/Confluence drafts are not published external records. Power BI is not complete until its semantic model, PBIX, and reconciliation evidence exist.
