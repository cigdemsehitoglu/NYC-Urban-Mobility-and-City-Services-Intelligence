# Warehouse SQL Showcase

These SQL files are **reviewable examples / next-step templates**, not evidence that every statement has been executed. They are deliberately split by platform.

## BigQuery

The metadata inventory is a read-oriented query against regional `INFORMATION_SCHEMA`. The mart row-count query reads the three Q2 mart tables and may incur BigQuery query charges depending on billing and optimization. The expected row counts are from the completed 2026-12-23 dbt validation: 91, 545, and 261.

## Snowflake

The context/schema inventory uses session context and `SHOW` metadata commands. The mart row-count query reads three prospective mart objects in `NYC_MOBILITY.DBT_MARTS`. **It has not been executed** and will require those objects to exist; it may start `COMPUTE_WH` and incur compute charges.

Do not describe these example scripts as executed until you save the actual query output and run metadata. Do not run the Snowflake row-count query before explicitly accepting warehouse compute usage.
