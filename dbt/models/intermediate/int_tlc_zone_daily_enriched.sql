SELECT
    f.date_key,
    d.calendar_date,
    f.zone_id,
    z.zone_name,
    z.borough,
    z.borough_key,
    z.service_zone,
    z.geography_type,
    f.trip_count,
    f.avg_trip_distance,
    f.avg_fare
FROM {{ ref('stg_tlc_zone_daily') }} AS f
INNER JOIN {{ ref('stg_dim_date') }} AS d
    ON f.date_key = d.date_key
LEFT JOIN {{ ref('stg_dim_zone') }} AS z
    ON f.zone_id = z.zone_id
