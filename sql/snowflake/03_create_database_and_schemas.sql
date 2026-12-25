-- Project database and transformation architecture.
-- Execute as ACCOUNTADMIN.
CREATE DATABASE IF NOT EXISTS NYC_MOBILITY
    COMMENT = 'NYC Urban Mobility and City Services Intelligence';

CREATE SCHEMA IF NOT EXISTS NYC_MOBILITY.LANDING
    COMMENT = 'Validated Gold source datasets ingested into Snowflake';

CREATE SCHEMA IF NOT EXISTS NYC_MOBILITY.DBT_STAGING
    COMMENT = 'dbt staging transformation layer';

CREATE SCHEMA IF NOT EXISTS NYC_MOBILITY.DBT_INTERMEDIATE
    COMMENT = 'dbt intermediate enrichment layer';

CREATE SCHEMA IF NOT EXISTS NYC_MOBILITY.DBT_MARTS
    COMMENT = 'Business-facing analytical data marts';

CREATE SCHEMA IF NOT EXISTS NYC_MOBILITY.AUDIT
    COMMENT = 'Data ingestion, validation and pipeline audit records';

SHOW DATABASES LIKE 'NYC_MOBILITY';
SHOW SCHEMAS IN DATABASE NYC_MOBILITY;
