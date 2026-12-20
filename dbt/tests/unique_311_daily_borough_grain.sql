SELECT date_key, borough_key
FROM {{ ref('stg_311_daily_borough') }}
GROUP BY date_key, borough_key
HAVING COUNT(*) > 1
