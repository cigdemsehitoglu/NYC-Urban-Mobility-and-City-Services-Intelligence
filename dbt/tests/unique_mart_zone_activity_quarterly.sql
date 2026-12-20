SELECT zone_id
FROM {{ ref('mart_zone_activity_quarterly') }}
GROUP BY zone_id
HAVING COUNT(*) > 1
