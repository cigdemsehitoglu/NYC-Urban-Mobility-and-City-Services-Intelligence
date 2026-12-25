-- BigQuery metadata inventory for the dbt target.
-- Read-oriented INFORMATION_SCHEMA query; execution is not included in this pack's validation evidence.
-- Project: nyc-mobility-intel-2026 | Location: europe-west6

SELECT
    table_schema,
    table_name,
    table_type
FROM
    `nyc-mobility-intel-2026.region-europe-west6.INFORMATION_SCHEMA.TABLES`
WHERE
    table_schema IN ('dbt_staging', 'dbt_intermediate', 'dbt_marts')
ORDER BY
    table_schema,
    table_name;
