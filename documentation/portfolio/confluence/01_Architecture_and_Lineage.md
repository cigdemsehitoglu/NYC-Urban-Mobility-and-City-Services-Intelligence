# Architecture and Data Lineage

## Scope

The principal dataset is NYC Yellow Taxi 2024. Supporting 311 and NOAA datasets cover Q2 2024 only (`2024-04-01` through `2024-06-30`). Annual TLC and Q2 integrated analytical domains remain separate.

## Processing flow

1. Bronze: 12 TLC monthly Parquet source files; 41,169,720 raw rows.
2. Silver: DuckDB and Spark independent transformations; each reports 41,155,980 accepted and 13,740 rejected.
3. Reconciliation: Spark monthly count and row-multiset parity validation passed for 12/12 months.
4. Annual TLC Gold: 41,155,924 in-scope 2024 trips; 56 accepted out-of-year rows retained as a separate exception output.
5. Q2 integrated Gold: seven tables covering TLC, 311, dimensions, and NOAA; 22,285 total rows across tables.
6. R Analytics: annual descriptive and advanced statistical outputs.
7. dbt: 7 staging, 4 intermediate, 3 mart models.
8. Warehouses: BigQuery validation completed; Snowflake authentication and local parsing completed, warehouse execution pending.
9. Power BI: planned final consumption layer.

## Source register

The authoritative local register is `data\bronze\source_manifest.csv`. It contains source acquisition metadata and hashes; use it for exact URLs/retrieval dates rather than reproducing unverifiable values in this page.
