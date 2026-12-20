SELECT
    t.date_key,
    t.calendar_date,
    t.year,
    t.quarter,
    t.month,
    t.month_name,
    t.day_name,
    t.is_weekend,
    t.total_trips,
    t.avg_trip_distance,
    t.avg_fare,
    w.precipitation_mm,
    w.max_temperature_c,
    w.min_temperature_c
FROM {{ ref('int_tlc_daily_enriched') }} AS t
LEFT JOIN {{ ref('int_weather_daily_enriched') }} AS w
    ON t.date_key = w.date_key
