SELECT date_key, borough_key
FROM {{ ref('mart_borough_311_service') }}
GROUP BY date_key, borough_key
HAVING COUNT(*) > 1
