# ETL — Extraction, Transformation, and Loading

## Purpose

Extract only small, grouped datasets from NYC TLC, NYC 311, and NOAA; preserve source provenance; and transform the returned summaries through Bronze, Silver, and Gold layers.

**ETL is implemented in Python scripts, not Jupyter notebooks.** The notebook suite is reserved for review, quality investigation, EDA, research, and model evaluation.

## Planned ETL files — 7 scripts

### Source extraction — 4 scripts

| File | Source | Required action | Bronze output |
|---|---|---|---|
| `src/ingestion/extract_tlc.py` | TLC `rwwi-khbc` | Run two Socrata aggregate queries | `tlc_hourly.parquet`, `tlc_zone_daily.parquet` |
| `src/ingestion/extract_311.py` | 311 `erm2-nwe9` | Run daily-borough and top-ten-category aggregate queries | `311_daily_borough.parquet`, `311_top_problem_types.parquet` |
| `src/ingestion/extract_noaa.py` | NOAA GHCND | Request TMAX/TMIN/PRCP for one station and the date window | `noaa_daily_raw.parquet` then pivoted `noaa_daily.parquet` |
| `src/ingestion/extract_zone_lookup.py` | TLC lookup CSV | Download and preserve the small reference file | `taxi_zone_lookup.csv` |

### Transformation and orchestration — 3 scripts

| File | Responsibility | Output |
|---|---|---|
| `src/etl/bronze_to_silver.py` | Explicit schemas, standard names, timestamp handling, type normalization, duplicate checks, source-level flags | Silver Parquet tables |
| `src/etl/silver_to_gold.py` | Reference joins, date/hour dimensions, borough rollups, analytical metrics | Gold Parquet tables |
| `src/etl/run_pipeline.py` | Run extraction and transformations in dependency order; write a run manifest | Run status and output manifest |

## Source queries

### TLC — two queries

1. **Hourly demand:** filter `tpep_pickup_datetime` to the 91-day window, group by pickup date and pickup hour, and return a trip count. This result should contain no more than 2,184 date-hour groups if a complete grid is later constructed; the API may return fewer observed groups.
2. **Daily zone demand:** apply the same pickup-date filter, group by pickup date and `pulocationid`, and return trip count. Include only additional aggregated measures that are explicitly used downstream (for example average `trip_distance` or `fare_amount`); do not download individual trip rows.

The 2024 dataset's public listing identifies 41.2 million records and 19 columns in its current catalog snapshot. That is source context, not the amount downloaded by this project.

### 311 — two queries

1. **Daily borough summary:** filter `created_date` to the study window, group by created date and borough, return `request_count`, and count records with a non-null `closed_date` as `closed_request_count`.
2. **Top ten problem categories:** filter the same date window, group by `complaint_type`, order by descending count, and return at most ten categories.

The top-ten table is a whole-period ranking, not a daily complaint-category time series. If category-by-day analysis is later required, its scope and expected row count must be explicitly revised.

### NOAA — one station/date-window request

Use dataset `GHCND`, station `GHCND:USW00094728`, dates 2024-04-01 through 2024-06-30, and datatypes `TMAX`, `TMIN`, `PRCP`. Request metric units where supported by the API. Retain datatype and date fields until values have been pivoted to one row per day. The source may not provide every datatype for every day; do not create observations that NOAA did not return.

### Taxi Zone Lookup

Download only the small lookup CSV from the official TLC page. Preserve `LocationID`, `Borough`, and `Zone` (plus any source fields that are useful). This is a reference file, not a trip-level dataset.

## Bronze / Silver / Gold contracts

### Bronze

- Source-shaped aggregate data.
- No business-rule imputation.
- Original API field names may be retained alongside standardized aliases if useful.
- A `run_manifest.json` records source URL, dataset ID, non-secret query parameters, date window, extraction timestamp, HTTP status, response count, output file size, and code version.

### Silver

- Standardized snake_case column names.
- Explicit Spark schemas and documented data types.
- `pickup_date`, `pickup_hour`, `pulocationid`, `borough`, and weather dates normalized consistently.
- Duplicate aggregate keys detected and resolved only by a documented rule.
- Unknown or missing zone mappings retained as an explicit unknown/unmatched category and counted.
- Weather absent values remain null; no blanket fill-forward.

### Gold

Planned analytical tables:

- `fact_taxi_hourly`: date × hour trip counts.
- `fact_taxi_zone_daily`: date × pickup zone counts and permitted aggregate measures.
- `fact_city_services_daily`: date × borough request and closure counts.
- `fact_mobility_weather_daily`: date-level taxi total joined to daily weather.
- `dim_date`, `dim_hour`, `dim_borough`, `dim_taxi_zone`.

A taxi borough roll-up is derived by joining `fact_taxi_zone_daily` to the Taxi Zone Lookup. Preserve the zone-level fact as the auditable source for the roll-up.

## Extraction response count clarification

The listed design contains **five logical analytical aggregate outputs** (two TLC, two 311, and one NOAA) plus **one small Taxi Zone Lookup file**. The source plan's earlier wording of “six small data responses” does not match its enumerated query list; this blueprint uses the explicit five-query breakdown rather than inventing a sixth analytical query. NOAA pagination or metadata calls may create additional HTTP responses, but they are not additional analytical datasets.

## Expected data volume

The design estimate is approximately 28,000 rows overall, not a guaranteed count. Key expected groups: up to 2,184 hourly taxi buckets; approximately 25,000 or fewer daily-zone groups; roughly 455–546 daily-borough groups; 10 problem types; and up to 273 raw NOAA datatype/day values before pivoting. Actual counts must be measured and logged.

## Required ETL controls

- Use an inclusive start and exclusive end timestamp (`2024-07-01`) for Socrata date filters.
- Verify pagination and ensure all grouped response pages are collected.
- Retry transient HTTP failures with bounded exponential backoff.
- Respect NOAA's documented request limits; keep extraction to the minimum number of calls.
- Use API parameters, not string concatenation, where the client library supports it.
- Log query metadata but never credentials.
- Save output atomically to a run-specific temporary path, then promote only after validation; do not overwrite previous runs silently.
- Record SHA-256 checksums for output files if reproducibility/audit needs them.
- Check extraction freshness and date coverage before transformation.

## Output locations

```text
data/
  bronze/
  silver/
  gold/
  samples/
```

Do not commit Bronze, Silver, or Gold datasets. Keep only tiny synthetic examples in `data/samples/` if needed.

## Completion evidence

The ETL stage is complete only when all four source extractors run, all seven scripts exist, all outputs and manifests are generated, the actual sizes are recorded, and Bronze/Silver/Gold validation passes. Until then, this document describes the intended design only.
