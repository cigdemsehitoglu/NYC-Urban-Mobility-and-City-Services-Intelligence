-- Read-only previews; no DDL/DML and no model builds.
SELECT * FROM `nyc-mobility-intel-2026.dbt_marts.mart_daily_mobility_weather` LIMIT 20;
SELECT * FROM `nyc-mobility-intel-2026.dbt_marts.mart_borough_311_service` LIMIT 20;
SELECT * FROM `nyc-mobility-intel-2026.dbt_marts.mart_zone_activity_quarterly` LIMIT 20;
-- Run only when you accept possible BigQuery query billing.
