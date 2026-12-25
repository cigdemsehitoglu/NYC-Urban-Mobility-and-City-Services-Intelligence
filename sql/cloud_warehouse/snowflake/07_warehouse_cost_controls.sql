-- Warehouse and Resource Monitor configuration verification.
-- SHOW commands are read-only. SUSPEND is included as a commented operational
-- action because the warehouse was suspended after the implementation work.

USE ROLE ACCOUNTADMIN;

SHOW WAREHOUSES LIKE 'NYC_TRANSFORM_WH';
SHOW RESOURCE MONITORS LIKE 'NYC_TRIAL_WH_MONITOR';

-- The warehouse was manually suspended after testing:
-- ALTER WAREHOUSE NYC_TRANSFORM_WH SUSPEND;
