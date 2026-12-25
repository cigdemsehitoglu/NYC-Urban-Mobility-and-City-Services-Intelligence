{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if target.type == 'snowflake' -%}
        {%- if custom_schema_name is none -%}
            {{ target.schema }}
        {%- else -%}
            {{ custom_schema_name | trim }}
        {%- endif -%}
    {%- elif target.type == 'bigquery' -%}
        {%- if custom_schema_name is none -%}
            {{ target.schema | lower }}
        {%- else -%}
            {{ custom_schema_name | trim | lower }}
        {%- endif -%}
    {%- else -%}
        {{ target.schema }}
    {%- endif -%}
{%- endmacro %}
