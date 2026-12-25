-- Snowflake dbt object inventory.
-- SHOW statements inspect metadata. Not executed by the connection-only authentication check.
-- Confirm the intended role has visibility to the target schemas before interpreting empty results.

SHOW TABLES IN SCHEMA NYC_MOBILITY.DBT_STAGING;
SHOW TABLES IN SCHEMA NYC_MOBILITY.DBT_INTERMEDIATE;
SHOW TABLES IN SCHEMA NYC_MOBILITY.DBT_MARTS;
