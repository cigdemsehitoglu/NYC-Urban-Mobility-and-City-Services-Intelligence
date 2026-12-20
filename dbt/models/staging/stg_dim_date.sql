SELECT *
FROM {{ source('gold', 'dim_date') }}
