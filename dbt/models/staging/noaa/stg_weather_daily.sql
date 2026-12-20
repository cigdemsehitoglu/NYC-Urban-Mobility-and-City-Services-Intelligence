SELECT
    date_key,
    station_id,
    precipitation_mm,
    max_temperature_c,
    min_temperature_c
FROM {{ source('gold', 'fact_weather_daily') }}
