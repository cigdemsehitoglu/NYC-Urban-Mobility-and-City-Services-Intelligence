# Data Dictionary — Planned Analytical Fields

This is the target project-level dictionary. Final names and types must be confirmed against actual API responses before implementation is marked complete.

## TLC hourly table — `tlc_hourly`

| Field | Type | Definition |
|---|---|---|
| `pickup_date` | DATE | Local New York pickup date |
| `pickup_hour` | INT | Hour of pickup, 0–23 |
| `trip_count` | BIGINT | Number of source trips in the date-hour group |

## TLC daily zone table — `tlc_zone_daily`

| Field | Type | Definition |
|---|---|---|
| `pickup_date` | DATE | Local New York pickup date |
| `pulocationid` | INT | TLC pickup taxi zone ID |
| `trip_count` | BIGINT | Number of source trips in the date-zone group |
| `avg_trip_distance` | DOUBLE, optional | Average source trip distance if retained |
| `avg_fare_amount` | DOUBLE, optional | Average source fare amount if retained |

Optional metrics must be retained only if they are actually queried and needed for analysis.

## 311 daily borough table — `311_daily_borough`

| Field | Type | Definition |
|---|---|---|
| `created_date` | DATE | Local created date |
| `borough` | STRING | Borough category reported by 311; preserve unknown/unspecified |
| `request_count` | BIGINT | Count of service requests |
| `closed_request_count` | BIGINT | Count where `closed_date` is not null |
| `closure_rate` | DOUBLE | Closed / total when total > 0; otherwise null; derived in Silver/Gold |

A closure rate is a descriptive ratio, not an SLA measure.

## 311 top category table — `311_top_problem_types`

| Field | Type | Definition |
|---|---|---|
| `complaint_type` | STRING | Problem category value from source |
| `request_count` | BIGINT | Count during full study period |
| `rank` | INT | Descending count rank, up to 10 |

The source field is named `complaint_type` in the API even though display terminology may use “Problem”. Preserve the original source field name in lineage metadata.

## NOAA daily table — `noaa_daily`

| Field | Type | Definition |
|---|---|---|
| `weather_date` | DATE | Observation date |
| `station_id` | STRING | `GHCND:USW00094728` |
| `tmax_c` | DOUBLE, nullable | Daily maximum temperature in degrees Celsius after metric conversion |
| `tmin_c` | DOUBLE, nullable | Daily minimum temperature in degrees Celsius after metric conversion |
| `prcp_mm` | DOUBLE, nullable | Daily precipitation in millimeters after metric conversion |

Retain original datatype/value/unit metadata in Bronze or the run manifest so converted metrics can be audited.

## Taxi zone lookup — `dim_taxi_zone`

| Field | Type | Definition |
|---|---|---|
| `location_id` | INT | TLC taxi zone ID |
| `borough` | STRING | Borough name/category from lookup |
| `zone` | STRING | Taxi zone name |

## Gold measures

| Measure | Definition |
|---|---|
| `trip_count` | Count of Yellow Taxi pickup records in the stated aggregate bucket |
| `request_count` | Number of 311 requests created in the stated date/borough bucket |
| `closed_request_count` | Number of those requests with a non-null closed date in the extract |
| `closure_rate` | `closed_request_count / request_count` for positive denominators |
| `daily_taxi_total` | Sum of zone or hourly taxi counts for the date; reconciliation required |
| `tmax_c`, `tmin_c`, `prcp_mm` | NOAA daily values for the named station only |
