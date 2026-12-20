SELECT
    f.date_key,
    d.calendar_date,
    d.year,
    d.quarter,
    d.month,
    d.month_name,
    d.day_name,
    d.is_weekend,
    f.borough_key,
    b.borough_name,
    b.geography_type,
    f.total_requests,
    f.closed_requests
FROM {{ ref('stg_311_daily_borough') }} AS f
INNER JOIN {{ ref('stg_dim_date') }} AS d
    ON f.date_key = d.date_key
LEFT JOIN {{ ref('stg_dim_borough') }} AS b
    ON f.borough_key = b.borough_key
