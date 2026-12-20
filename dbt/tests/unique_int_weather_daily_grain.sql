SELECT date_key, station_id
FROM {{ ref('int_weather_daily_enriched') }}
GROUP BY date_key, station_id
HAVING COUNT(*) > 1
