SELECT
    date_key,
    zone_id,
    trip_count,
    avg_trip_distance,
    avg_fare
FROM {{ source('gold', 'fact_tlc_zone_daily') }}
