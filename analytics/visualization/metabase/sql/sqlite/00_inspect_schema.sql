-- Run in Metabase SQL editor against the connected SQLite snapshot.
SELECT name AS table_name
FROM sqlite_master
WHERE type='table'
ORDER BY name;

-- Example: inspect annual zone-day columns and sample rows.
PRAGMA table_info('tlc_zone_day_2024');
SELECT * FROM tlc_zone_day_2024 LIMIT 20;
