SELECT date_key, zone_id
FROM {{ ref('int_tlc_zone_daily_enriched') }}
GROUP BY date_key, zone_id
HAVING COUNT(*) > 1
