SELECT date_key
FROM {{ ref('mart_daily_mobility_weather') }}
GROUP BY date_key
HAVING COUNT(*) > 1
