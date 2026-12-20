SELECT date_key, borough_key
FROM {{ ref('int_311_daily_borough_enriched') }}
GROUP BY date_key, borough_key
HAVING COUNT(*) > 1
