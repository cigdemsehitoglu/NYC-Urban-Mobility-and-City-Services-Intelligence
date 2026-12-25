-- Adapter-neutral Q2 mart row-count contract.
-- This is intentionally read-only: dbt test executes a SELECT and expects zero rows.
with observed as (
    select
        'mart_daily_mobility_weather' as model_name,
        count(*) as observed_rows,
        91 as expected_rows
    from {{ ref('mart_daily_mobility_weather') }}

    union all

    select
        'mart_borough_311_service' as model_name,
        count(*) as observed_rows,
        545 as expected_rows
    from {{ ref('mart_borough_311_service') }}

    union all

    select
        'mart_zone_activity_quarterly' as model_name,
        count(*) as observed_rows,
        261 as expected_rows
    from {{ ref('mart_zone_activity_quarterly') }}
)

select *
from observed
where observed_rows <> expected_rows
