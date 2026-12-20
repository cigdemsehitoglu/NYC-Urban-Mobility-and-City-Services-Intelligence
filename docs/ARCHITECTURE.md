# Architecture

## Logical flow

```text
External sources
  |-- NYC Open Data: TLC 2024 Yellow Taxi (`rwwi-khbc`)
  |-- NYC Open Data: 311 from 2020 to Present (`erm2-nwe9`)
  |-- NOAA NCEI: GHCND / Central Park station
  `-- TLC Taxi Zone Lookup
        |
        v
Python extraction (4 scripts)
  - Server-side filters and grouping for TLC and 311
  - One-station / one-window NOAA request
  - Small taxi-zone reference download
        |
        v
Bronze: compact source aggregates + provenance manifest
        |
        v
PySpark Bronze-to-Silver
  - Explicit schemas
  - Standard names and types
  - Time and null normalization
  - Duplicate / source contract checks
        |
        v
Silver: conformed source tables
        |
        v
PySpark Silver-to-Gold
  - Taxi zone lookup join
  - Taxi zone / borough rollups
  - Daily taxi + weather alignment
  - 311 rate and metric derivation
        |
        v
Gold facts and dimensions
  |-- Local EDA / quality / research notebooks
  |-- R statistics
  |-- scikit-learn model comparison
  `-- Optional BigQuery tables, views, and SQL
```

## Layer contracts

| Layer | Goal | Mutability / handling |
|---|---|---|
| Bronze | Preserve source-shaped aggregate outputs and extraction evidence | Immutable per run; do not silently overwrite |
| Silver | Standardize formats and apply documented cleaning rules | Regenerable from Bronze |
| Gold | Analytical business tables and metrics | Regenerable from Silver |

## Grain of primary datasets

| Table | Grain |
|---|---|
| `tlc_hourly` | One observed pickup date × pickup hour |
| `tlc_zone_daily` | One pickup date × pickup taxi zone |
| `311_daily_borough` | One created date × borough category (including unknown if returned) |
| `311_top_problem_types` | One problem category for the full study window; at most ten rows |
| `noaa_daily` | One date × one station after datatype pivot; at most 91 dates |
| `fact_taxi_hourly` | One date × hour |
| `fact_taxi_zone_daily` | One date × taxi zone |
| `fact_city_services_daily` | One date × borough |
| `fact_mobility_weather_daily` | One date |

## Important joins

- `tlc_zone_daily.pulocationid` → `dim_taxi_zone.location_id`.
- `dim_taxi_zone.borough` → `dim_borough.borough_name`.
- Taxi daily date → NOAA date.
- 311 created date → `dim_date.date`.

Weather-to-hourly joins repeat a daily observation across up to 24 hourly buckets. This is expected, but analyses must avoid treating the repeated values as 24 independent weather measurements.
