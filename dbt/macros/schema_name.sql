{# Use the plain names silver / gold instead of dbt's default main_silver / main_gold. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name or target.schema }}
{%- endmacro %}
