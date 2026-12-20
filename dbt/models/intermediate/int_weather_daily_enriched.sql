SELECT
    f.date_key,
    d.calendar_date,
    d.year,
    d.quarter,
    d.month,
    d.month_name,
    d.day_name,
    d.is_weekend,
    f.station_id,
    f.precipitation_mm,
    f.max_temperature_c,
    f.min_temperature_c
FROM {{ ref('stg_weather_daily') }} AS f
INNER JOIN {{ ref('stg_dim_date') }} AS d
    ON f.date_key = d.date_key
