SELECT
    date_key,
    calendar_date,
    year,
    quarter,
    month,
    month_name,
    day_name,
    is_weekend,
    borough_key,
    borough_name,
    geography_type,
    total_requests,
    closed_requests,
    total_requests - closed_requests AS open_or_unclosed_requests,
    CASE
        WHEN total_requests > 0
        THEN {{ nyc_percentage_2dp('closed_requests', 'total_requests') }}
        ELSE NULL
    END AS cohort_closure_rate_pct
FROM {{ ref('int_311_daily_borough_enriched') }}
