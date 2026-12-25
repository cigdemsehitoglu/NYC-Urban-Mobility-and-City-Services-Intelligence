# Snowflake Source Schema Inventory

## Purpose

Complete source-level Parquet schema inventory captured before Snowflake
ingestion. Column names, Arrow data types, nullability, row counts and
SHA-256 hashes are derived from the local Gold Parquet files.

## Type Mapping

| Arrow type | Snowflake type |
|---|---|
| int32 | NUMBER(10,0) |
| int64 | NUMBER(19,0) |
| double | FLOAT |
| string | VARCHAR |
| bool | BOOLEAN |
| date32[day] | DATE |

These are proposed ingestion mappings. The actual Snowflake table
metadata must be checked after loading.

## Source Summary

| Table | Rows | Columns |
|---|---:|---:|
| dim_date | 91 | 21 |
| dim_zone | 265 | 6 |
| dim_borough | 6 | 3 |
| fact_tlc_daily | 91 | 4 |
| fact_tlc_zone_daily | 21,196 | 5 |
| fact_311_daily_borough | 545 | 4 |
| fact_weather_daily | 91 | 5 |
| **Total** | **22,285** | **48** |

Total Parquet size: 0.278938 MB.

## Detailed Column Definitions

## dim_date

- Source: `dim_date.parquet`
- Rows: 91
- Columns: 21
- Size: 5,140 bytes
- SHA-256: `27045621bed4a5225ad631bf3021ecc5141d2e46155271fd03eaa80ee8a01532`

| Column | Arrow type | Snowflake type | Nullable |
|---|---|---|---|
| date_key | int32 | NUMBER(10,0) | False |
| calendar_date | date32[day] | DATE | False |
| year | int32 | NUMBER(10,0) | False |
| iso_year | int32 | NUMBER(10,0) | False |
| quarter | int32 | NUMBER(10,0) | False |
| quarter_name | string | VARCHAR | False |
| month | int32 | NUMBER(10,0) | False |
| month_name | string | VARCHAR | False |
| year_month_key | int32 | NUMBER(10,0) | False |
| year_month | string | VARCHAR | False |
| day_of_month | int32 | NUMBER(10,0) | False |
| day_of_year | int32 | NUMBER(10,0) | False |
| day_of_week | int32 | NUMBER(10,0) | False |
| day_name | string | VARCHAR | False |
| iso_week | int32 | NUMBER(10,0) | False |
| is_weekend | bool | BOOLEAN | False |
| is_weekday | bool | BOOLEAN | False |
| month_start_date | date32[day] | DATE | False |
| month_end_date | date32[day] | DATE | False |
| quarter_start_date | date32[day] | DATE | False |
| year_start_date | date32[day] | DATE | False |

## dim_zone

- Source: `dim_zone.parquet`
- Rows: 265
- Columns: 6
- Size: 4,684 bytes
- SHA-256: `d8e0aacd82cfb4bad59bd29124b0b4779048e43b9d9aa80b1c6875e6c22b6fc4`

| Column | Arrow type | Snowflake type | Nullable |
|---|---|---|---|
| zone_id | int32 | NUMBER(10,0) | False |
| borough | string | VARCHAR | False |
| borough_key | string | VARCHAR | False |
| zone_name | string | VARCHAR | False |
| service_zone | string | VARCHAR | False |
| geography_type | string | VARCHAR | False |

## dim_borough

- Source: `dim_borough.parquet`
- Rows: 6
- Columns: 3
- Size: 723 bytes
- SHA-256: `4fe28d63f990d612cc7693d5838eabee2b99cdfbdcb9267eb466e7f9bbe94638`

| Column | Arrow type | Snowflake type | Nullable |
|---|---|---|---|
| borough_key | string | VARCHAR | False |
| borough_name | string | VARCHAR | False |
| geography_type | string | VARCHAR | False |

## fact_tlc_daily

- Source: `fact_tlc_daily.parquet`
- Rows: 91
- Columns: 4
- Size: 2,122 bytes
- SHA-256: `6fa605343e73b322553cb22ee756256096599546e5de8812c48dce8a194f6496`

| Column | Arrow type | Snowflake type | Nullable |
|---|---|---|---|
| date_key | int32 | NUMBER(10,0) | True |
| total_trips | int64 | NUMBER(19,0) | False |
| avg_trip_distance | double | FLOAT | False |
| avg_fare | double | FLOAT | False |

## fact_tlc_zone_daily

- Source: `fact_tlc_zone_daily.parquet`
- Rows: 21,196
- Columns: 5
- Size: 274,387 bytes
- SHA-256: `3c7370270f0e99889dad67fd3415fd9382bfc87365a6c907173ef77b068e7f22`

| Column | Arrow type | Snowflake type | Nullable |
|---|---|---|---|
| date_key | int32 | NUMBER(10,0) | True |
| zone_id | int32 | NUMBER(10,0) | False |
| trip_count | int64 | NUMBER(19,0) | False |
| avg_trip_distance | double | FLOAT | False |
| avg_fare | double | FLOAT | False |

## fact_311_daily_borough

- Source: `fact_311_daily_borough.parquet`
- Rows: 545
- Columns: 4
- Size: 3,593 bytes
- SHA-256: `cbc2fcb548e52ce4d4252df0ccb93dd570136bf5b4d88bac1c26cae9905fdc71`

| Column | Arrow type | Snowflake type | Nullable |
|---|---|---|---|
| date_key | int32 | NUMBER(10,0) | True |
| borough_key | string | VARCHAR | True |
| total_requests | int64 | NUMBER(19,0) | False |
| closed_requests | int64 | NUMBER(19,0) | False |

## fact_weather_daily

- Source: `fact_weather_daily.parquet`
- Rows: 91
- Columns: 5
- Size: 1,839 bytes
- SHA-256: `839bc53018ded9f184255ff7f9d54b9a5c55c2f18ff4f28036de69aac62e2582`

| Column | Arrow type | Snowflake type | Nullable |
|---|---|---|---|
| date_key | int32 | NUMBER(10,0) | True |
| station_id | string | VARCHAR | False |
| precipitation_mm | double | FLOAT | False |
| max_temperature_c | double | FLOAT | False |
| min_temperature_c | double | FLOAT | False |

## Validation Rules

- All seven expected source files must exist.
- Row counts must match the approved Gold inventory.
- SHA-256 must be recorded before upload.
- Column names and types must be preserved.
- Snowflake target metadata must be reconciled after ingestion.
- Source files must remain unchanged during ingestion.

## Status

LOCAL SOURCE INVENTORY: VALIDATED

SNOWFLAKE INGESTION: PENDING
