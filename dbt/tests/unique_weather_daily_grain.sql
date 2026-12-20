SELECT date_key, station_id
FROM {{ ref('stg_weather_daily') }}
GROUP BY date_key, station_id
HAVING COUNT(*) > 1
