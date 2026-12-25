-- Snowflake session and schema metadata inspection.
-- These statements are examples and were not executed as part of the verified connection-only test.
-- Connection-only evidence used account WKMIPQT-ZK38613 and role NYC_DBT_ROLE.

SELECT
    CURRENT_ACCOUNT() AS account_name,
    CURRENT_ROLE() AS active_role,
    CURRENT_DATABASE() AS active_database,
    CURRENT_SCHEMA() AS active_schema,
    CURRENT_WAREHOUSE() AS active_warehouse;

SHOW SCHEMAS IN DATABASE NYC_MOBILITY;
