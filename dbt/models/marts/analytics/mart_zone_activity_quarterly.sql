SELECT
    zone_id,
    zone_name,
    borough,
    borough_key,
    service_zone,
    geography_type,
    SUM(trip_count) AS total_trips_q2,
    COUNT(DISTINCT date_key) AS active_days,
    MIN(calendar_date) AS first_activity_date,
    MAX(calendar_date) AS last_activity_date
FROM {{ ref('int_tlc_zone_daily_enriched') }}
GROUP BY
    zone_id,
    zone_name,
    borough,
    borough_key,
    service_zone,
    geography_type
