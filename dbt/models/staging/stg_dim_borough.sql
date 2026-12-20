SELECT *
FROM {{ source('gold', 'dim_borough') }}
