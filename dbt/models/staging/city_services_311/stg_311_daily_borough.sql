SELECT
    date_key,
    borough_key,
    total_requests,
    closed_requests
FROM {{ source('gold', 'fact_311_daily_borough') }}
