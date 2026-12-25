# Architecture and Data Flow

## Logical architecture

```text
TLC Yellow Taxi 2024 monthly Parquet (Bronze)
                 |
       +---------+---------+
       |                   |
  DuckDB Silver        Spark Silver
       |                   |
       +---- reconciliation / parity ----+
                                         |
                         Annual TLC Gold (2024)
                         - daily fact
                         - hourly fact
                         - zone-daily fact
                         - payment-daily fact
                                         |
                                   Base R analytics
                                         |
                              Advanced R analytics

Q2 311 + NOAA + TLC inputs (Q2 only)
                 |
          Q2 integrated Gold
                 |
       dbt staging / intermediate / marts
                 |
       +---------+-----------+
       |                     |
   BigQuery             Snowflake
   comparative          planned primary target;
   warehouse validation key-pair auth + local parse
                         verified; dbt execution pending

Final presentation layer: Power BI (planned, not yet implemented)
```

## Storage zones

- **Bronze**: source-aligned raw files and source manifest.
- **Silver**: validated accepted records and explicit rejected records. DuckDB and Spark outputs are independently produced and reconciled.
- **Gold**: analytical facts/dimensions at declared grains. Annual TLC and Q2 integrated Gold are separate subject areas.
- **Analytics**: timestamped R input snapshots and report outputs.
- **Warehouse/dbt**: staging, intermediate, and mart models; BigQuery and Snowflake are handled as distinct targets with distinct evidence.
- **Documentation/evidence**: data dictionaries, model contracts, validation reports, decisions, and reproducibility notes.

## Engineering principles

1. Bronze and validated Silver outputs are immutable inputs to later stages unless an approved rebuild is explicitly planned.
2. Do not overwrite existing `target`, report, or data directories as a side effect of validation; use isolated output paths.
3. Every quality result should identify the population, grain, period, and implementation that produced it.
4. A successful connection is not equivalent to a successful warehouse model build.
5. A successful local `dbt parse` is not evidence of warehouse execution.
6. Warehouse tests may incur query/compute cost; separate no-warehouse checks from query-running checks.
