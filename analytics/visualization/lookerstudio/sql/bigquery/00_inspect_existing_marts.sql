-- Read-only metadata discovery. Existing project and dataset only.
SELECT table_name, column_name, data_type, ordinal_position
FROM `nyc-mobility-intel-2026.dbt_marts.INFORMATION_SCHEMA.COLUMNS`
WHERE table_name IN (
  'mart_daily_mobility_weather',
  'mart_borough_311_service',
  'mart_zone_activity_quarterly'
)
ORDER BY table_name, ordinal_position;
