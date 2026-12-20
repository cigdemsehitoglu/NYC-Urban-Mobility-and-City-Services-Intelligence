SELECT
    date_key,
    total_trips,
    avg_trip_distance,
    avg_fare
FROM {{ source('gold', 'fact_tlc_daily') }}
