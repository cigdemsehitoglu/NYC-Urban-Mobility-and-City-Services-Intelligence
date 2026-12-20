SELECT date_key
FROM {{ ref('int_tlc_daily_enriched') }}
GROUP BY date_key
HAVING COUNT(*) > 1
