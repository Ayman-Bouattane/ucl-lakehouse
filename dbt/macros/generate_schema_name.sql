{#
  Use fixed medallion schema names (ucl_bronze, ucl_silver, ucl_gold) on every
  target instead of dbt's default "<target_schema>_<custom_schema>" concatenation.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        ucl_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
