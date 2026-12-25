{% macro nyc_percentage_2dp(numerator, denominator) -%}
    {%- if target.type == 'snowflake' -%}
        CAST(
            ROUND(
                100 * CAST({{ numerator }} AS NUMBER(38, 6))
                / NULLIF(
                    CAST({{ denominator }} AS NUMBER(38, 6)),
                    0
                ),
                2
            )
            AS NUMBER(38, 2)
        )
    {%- elif target.type == 'bigquery' -%}
        CAST(
            ROUND(
                SAFE_DIVIDE(
                    CAST({{ numerator }} AS NUMERIC)
                    * CAST(100 AS NUMERIC),
                    CAST({{ denominator }} AS NUMERIC)
                ),
                2
            )
            AS NUMERIC
        )
    {%- elif target.type == 'duckdb' -%}
        CAST(
            ROUND(
                100 * CAST({{ numerator }} AS DECIMAL(38, 6))
                / NULLIF(
                    CAST({{ denominator }} AS DECIMAL(38, 6)),
                    0
                ),
                2
            )
            AS DECIMAL(38, 2)
        )
    {%- else -%}
        {{ exceptions.raise_compiler_error(
            "Unsupported adapter for nyc_percentage_2dp: " ~ target.type
        ) }}
    {%- endif -%}
{%- endmacro %}