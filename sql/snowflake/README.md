# Snowflake SQL scripts

These scripts reproduce the initial Snowflake infrastructure setup. They are ordered by dependency and intended to be executed as individual files/statements from Snowsight Workspaces.

## Execution notes

- Use `ACCOUNTADMIN` only for administrative setup and grants.
- The regular transformation role is `NYC_DBT_ROLE`.
- The project warehouse is created with `AUTO_RESUME = FALSE` and initially suspended.
- Do not run `ALTER WAREHOUSE ... RESUME` until intentionally executing an approved workload.
- `CREATE ... IF NOT EXISTS` scripts are designed to be re-runnable where possible.
- The resource monitor controls only the attached warehouse, not total account spend.
- Review and adapt user names before running the role-assignment statement in another account.

## Script order

1. `01_create_resource_monitor.sql`
2. `02_create_project_warehouse.sql`
3. `03_create_database_and_schemas.sql`
4. `04_create_dbt_role.sql`
5. `05_grant_dbt_role.sql`
6. `06_validate_project_setup.sql`

The statements record the configuration created during initial setup. They do not create or load any LANDING source tables.
