# Architecture and Data Flow

## Logical flow

1. **Bronze:** twelve monthly 2024 TLC Parquet source files, plus separately scoped Q2 311 and NOAA source extracts.
2. **Silver:** DuckDB and Spark transformation paths produce accepted and rejected populations with documented contracts.
3. **Validation:** monthly Spark parity/physical checks and annual Deequ contracts provide independent quality evidence.
4. **Gold:** annual TLC fact tables; separate Q2 integrated facts and dimensions for TLC, 311, and weather.
5. **Analytics:** Base R descriptive analysis and advanced statistical diagnostics over annual TLC aggregates.
6. **Analytics engineering:** dbt staging, intermediate, and mart models.
7. **Warehouses:** BigQuery validation complete; Snowflake connection and local parse complete, remote model validation pending.
8. **Consumption:** Power BI planned as the final semantic/report layer.

## Questions answered

- Where does each dataset enter the platform?
- Which transformations and validation gates exist?
- Which branches are annual and which are Q2-only?
- Where are the consumption-layer boundaries?

## Key counts

- TLC Bronze input: 41,169,720 rows.
- Silver accepted/rejected: 41,155,980 / 13,740.
- Annual Gold in-scope: 41,155,924; retained out-of-year exceptions: 56.
- Q2 integrated Gold: seven tables, 22,285 total rows.

## Architecture rule

Do not join annual TLC facts to Q2-only 311/weather and then label the result full-year. Any expansion of 311 or NOAA coverage requires a new data acquisition and validation scope.
