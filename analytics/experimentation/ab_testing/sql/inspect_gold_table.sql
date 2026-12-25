-- Local DuckDB inspection example. Replace the path with the actual Gold Parquet directory.
-- This is read-only and does not connect to BigQuery or Snowflake.

DESCRIBE
SELECT *
FROM read_parquet('data/gold/tlc_annual_2024_v1/fact_tlc_zone_daily_2024/**/*.parquet');

SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT pickup_date) AS distinct_dates,
    COUNT(DISTINCT pickup_location_id) AS distinct_pickup_zones,
    MIN(pickup_date) AS min_pickup_date,
    MAX(pickup_date) AS max_pickup_date,
    SUM(CASE WHEN trip_count < 0 THEN 1 ELSE 0 END) AS negative_trip_count_rows
FROM read_parquet('data/gold/tlc_annual_2024_v1/fact_tlc_zone_daily_2024/**/*.parquet');

-- Expected table grain is one row per pickup_date x pickup_location_id.
SELECT
    pickup_date,
    pickup_location_id,
    COUNT(*) AS rows_at_grain
FROM read_parquet('data/gold/tlc_annual_2024_v1/fact_tlc_zone_daily_2024/**/*.parquet')
GROUP BY 1, 2
HAVING COUNT(*) > 1
ORDER BY rows_at_grain DESC;
