-- Create dedicated least-privilege transformation role.
-- Execute as ACCOUNTADMIN.
CREATE ROLE IF NOT EXISTS NYC_DBT_ROLE
    COMMENT = 'Least-privilege role for NYC Mobility dbt transformations';

SHOW ROLES LIKE 'NYC_DBT_ROLE';
