# dbt ? NYC Urban Mobility & City Services Intelligence

## Purpose

This dbt project manages SQL transformations, data tests, model
documentation, and lineage for the NYC mobility and city services
analytical dataset.

## Architecture

- Source layer: validated Gold Parquet datasets.
- Staging: source-aligned views and standardized fields.
- Intermediate: reusable business logic and transformations.
- Marts: analytical tables designed for downstream analysis.

## Data platform

- dbt Core
- dbt-duckdb
- DuckDB
- Parquet

The original Gold Parquet files are treated as read-only dbt sources.
dbt transformations are stored separately in the configured DuckDB
database.

## Commands

Run from the project root:

```powershell
dbt debug --project-dir dbt
dbt parse --project-dir dbt
dbt run --project-dir dbt
dbt test --project-dir dbt
dbt docs generate --project-dir dbt
dbt docs serve --project-dir dbt
```

## Data scope

The integrated analytical period is 2024-04-01 through 2024-06-30.

The source datasets retain their documented grain and geographic
classifications. EWR, N/A, UNKNOWN, and Unspecified are not treated
as NYC boroughs.

## Data protection

Raw, Bronze, Silver, and Gold source files must not be overwritten
by dbt transformations. New dbt outputs belong in the separate
dbt DuckDB target.
