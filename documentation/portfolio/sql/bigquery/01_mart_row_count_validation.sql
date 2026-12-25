-- BigQuery Q2 mart row-count reconciliation.
-- Read-only SELECT. This query may incur query charges; it is a reusable evidence template.
-- The expected counts below are supported by the completed 2026-12-23 validation report.

SELECT
    'mart_daily_mobility_weather' AS model_name,
    COUNT(*) AS actual_rows,
    91 AS expected_rows,
    COUNT(*) = 91 AS row_count_pass
FROM `nyc-mobility-intel-2026.dbt_marts.mart_daily_mobility_weather`

UNION ALL

SELECT
    'mart_borough_311_service' AS model_name,
    COUNT(*) AS actual_rows,
    545 AS expected_rows,
    COUNT(*) = 545 AS row_count_pass
FROM `nyc-mobility-intel-2026.dbt_marts.mart_borough_311_service`

UNION ALL

SELECT
    'mart_zone_activity_quarterly' AS model_name,
    COUNT(*) AS actual_rows,
    261 AS expected_rows,
    COUNT(*) = 261 AS row_count_pass
FROM `nyc-mobility-intel-2026.dbt_marts.mart_zone_activity_quarterly`
ORDER BY model_name;
