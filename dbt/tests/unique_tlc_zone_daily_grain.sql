SELECT date_key, zone_id
FROM {{ ref('stg_tlc_zone_daily') }}
GROUP BY date_key, zone_id
HAVING COUNT(*) > 1
