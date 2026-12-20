SELECT
    f.date_key,
    d.calendar_date,
    d.year,
    d.quarter,
    d.month,
    d.month_name,
    d.day_name,
    d.is_weekend,
    f.total_trips,
    f.avg_trip_distance,
    f.avg_fare
FROM {{ ref('stg_tlc_daily') }} AS f
INNER JOIN {{ ref('stg_dim_date') }} AS d
    ON f.date_key = d.date_key
