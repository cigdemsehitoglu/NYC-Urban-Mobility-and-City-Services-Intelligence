SELECT *
FROM {{ source('gold', 'dim_zone') }}
