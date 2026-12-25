-- Snowflake Q2 mart row-count reconciliation template.
-- NOT EXECUTED. Requires the three mart tables to exist.
-- SELECT queries may start the profile's COMPUTE_WH and incur warehouse compute charges.
-- Run only after explicit cost approval and after confirming objects with 01_dbt_object_inventory.sql.

SELECT 'MART_DAILY_MOBILITY_WEATHER' AS MODEL_NAME,
       COUNT(*) AS ACTUAL_ROWS,
       91 AS EXPECTED_ROWS,
       COUNT(*) = 91 AS ROW_COUNT_PASS
FROM NYC_MOBILITY.DBT_MARTS.MART_DAILY_MOBILITY_WEATHER

UNION ALL

SELECT 'MART_BOROUGH_311_SERVICE',
       COUNT(*),
       545,
       COUNT(*) = 545
FROM NYC_MOBILITY.DBT_MARTS.MART_BOROUGH_311_SERVICE

UNION ALL

SELECT 'MART_ZONE_ACTIVITY_QUARTERLY',
       COUNT(*),
       261,
       COUNT(*) = 261
FROM NYC_MOBILITY.DBT_MARTS.MART_ZONE_ACTIVITY_QUARTERLY
ORDER BY MODEL_NAME;
