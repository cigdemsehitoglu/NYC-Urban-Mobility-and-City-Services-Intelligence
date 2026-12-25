# Data Inventory and Lineage

## Source inventory

| Source | Dataset / identifier | Period | Role | Notes |
|---|---|---|---|---|
| NYC TLC | Yellow Taxi 2024 monthly Parquet | Jan–Dec 2024 | Primary trip-level source | 12 monthly files; 41,169,720 raw rows |
| NYC Open Data | 311 service requests (`erm2-nwe9`) | Q2 2024 | City-service context | Q2 only; request-category and borough rollups |
| NOAA | Station `USW00094728` | Q2 2024 | Weather context | Daily precipitation / maximum and minimum temperature inputs |
| TLC hourly/daily public aggregate | `rwwi-khbc` | Q2 2024 supporting snapshot | Source cross-check / context | Includes hourly and zone daily aggregate downloads |
| TLC zone reference | Project Q2 `dim_zone` | Reference snapshot | Zone identifier lookup | 263/263 known pickup IDs matched in advanced R preparation |

The repository's `data\bronze\source_manifest.csv` is the intended source-level provenance register and should remain the source of truth for exact URLs, retrieval dates, file hashes, and column inventories. Do not invent missing source URLs or retrieval dates in portfolio copy.

## Bronze inventory

- TLC Yellow Taxi: 12 monthly Parquet files; project-wide raw population is 41,169,720 rows.
- 311 Q2 and NOAA Q2 files are separate source inputs; they are not full-year datasets.
- The source manifest records acquisition metadata and hashes.

## Silver reconciliation

| Metric | Rows |
|---|---:|
| TLC raw input | 41,169,720 |
| DuckDB Silver accepted | 41,155,980 |
| DuckDB Silver rejected | 13,740 |
| Spark Silver accepted | 41,155,980 |
| Spark Silver rejected | 13,740 |

Spark validation completed for 12/12 months. Accepted/rejected counts matched DuckDB and row-multiset parity plus physical Parquet validation passed.

## Annual Gold reconciliation

The accepted Silver population contains 41,155,980 rows. Of these:

- 41,155,924 are in-scope 2024 records used by annual Gold.
- 56 accepted records fall outside the 2024 pickup-date scope and are retained in a separate exception Parquet.

The four annual Gold fact tables each reconcile to 41,155,924 total trips:

- `fact_tlc_daily_2024`
- `fact_tlc_hourly_2024`
- `fact_tlc_zone_daily_2024`
- `fact_tlc_payment_daily_2024`

## Q2 integrated Gold inventory

| Table | Rows | Grain / purpose |
|---|---:|---|
| `dim_date` | 91 | Q2 calendar dates |
| `dim_zone` | 265 | Zone reference dimension |
| `dim_borough` | 6 | Borough reference dimension |
| `fact_tlc_daily` | 91 | Q2 daily taxi aggregate |
| `fact_tlc_zone_daily` | 21,196 | Q2 zone-day taxi aggregate |
| `fact_311_daily_borough` | 545 | Q2 daily borough service-request aggregate |
| `fact_weather_daily` | 91 | Q2 daily weather aggregate |
| **Total** | **22,285** | Sum of table row counts; not a distinct-entity count |

## Lineage guardrails

- Annual TLC facts and Q2 integrated facts have different scope boundaries.
- Q2 `dim_zone` was used as an identifier lookup for known pickup-zone groups; it is not evidence of a full-year 311/weather join.
- Weather records should not be presented as proof of taxi-demand causation.
- Keep the source manifest and generated evidence reports with the project; this document summarizes, but does not replace, them.
