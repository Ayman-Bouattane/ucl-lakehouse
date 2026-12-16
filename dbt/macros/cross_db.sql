{#
  Cross-database helpers. Every model calls these instead of engine-specific SQL,
  so the same project builds on DuckDB (dev/CI) and Databricks (prod).
  Bronze payloads are kept as raw JSON text and pulled apart with JSONPath.
#}

{# ---------- reading bronze files ---------- #}

{% macro bronze_files(source_name, dataset) -%}
    {{ return(adapter.dispatch('bronze_files')(source_name, dataset)) }}
{%- endmacro %}

{% macro duckdb__bronze_files(source_name, dataset) -%}
(
    select
        _source,
        _dataset,
        _source_url,
        cast(_ingested_at as timestamp) as _ingested_at,
        cast(regexp_extract(filename, 'ingest_date=([0-9-]+)', 1) as date) as _ingest_date,
        regexp_extract(filename, '([^/]+)\.jsonl\.gz$', 1) as _part,
        payload
    from read_json(
        '{{ var("bronze_root") }}/{{ source_name }}/{{ dataset }}/ingest_date=*/*.jsonl.gz',
        format = 'newline_delimited',
        filename = true,
        columns = {
            '_source': 'VARCHAR', '_dataset': 'VARCHAR', '_source_url': 'VARCHAR',
            '_ingested_at': 'VARCHAR', 'payload': 'JSON'
        }
    )
)
{%- endmacro %}

{% macro databricks__bronze_files(source_name, dataset) -%}
(
    select
        _source,
        _dataset,
        _source_url,
        cast(_ingested_at as timestamp) as _ingested_at,
        cast(regexp_extract(_metadata.file_path, 'ingest_date=([0-9-]+)', 1) as date) as _ingest_date,
        regexp_extract(_metadata.file_path, '([^/]+)\\.jsonl\\.gz$', 1) as _part,
        payload
    from read_files(
        '{{ var("bronze_volume_root") }}/{{ source_name }}/{{ dataset }}/',
        format => 'json',
        pathGlobFilter => '*.jsonl.gz',
        schema => '_source STRING, _dataset STRING, _source_url STRING, _ingested_at STRING, payload STRING'
    )
)
{%- endmacro %}


{# ---------- JSON access (JSONPath, e.g. '$.team.id' or '$.competitors[0].score') ---------- #}

{% macro json_str(expr, path) -%}
    {{ return(adapter.dispatch('json_str')(expr, path)) }}
{%- endmacro %}
{% macro duckdb__json_str(expr, path) -%} json_extract_string({{ expr }}, '{{ path }}') {%- endmacro %}
{% macro databricks__json_str(expr, path) -%} get_json_object({{ expr }}, '{{ path }}') {%- endmacro %}

{# JSON sub-document, still as JSON, for chaining or unnesting #}
{% macro json_obj(expr, path) -%}
    {{ return(adapter.dispatch('json_obj')(expr, path)) }}
{%- endmacro %}
{% macro duckdb__json_obj(expr, path) -%} json_extract({{ expr }}, '{{ path }}') {%- endmacro %}
{% macro databricks__json_obj(expr, path) -%} get_json_object({{ expr }}, '{{ path }}') {%- endmacro %}

{# Set-returning: one output row per element of the JSON array at path #}
{% macro json_unnest(expr, path) -%}
    {{ return(adapter.dispatch('json_unnest')(expr, path)) }}
{%- endmacro %}
{% macro duckdb__json_unnest(expr, path) -%}
    unnest(cast(json_extract({{ expr }}, '{{ path }}') as json[]))
{%- endmacro %}
{% macro databricks__json_unnest(expr, path) -%}
    explode(from_json(get_json_object({{ expr }}, '{{ path }}'), 'array<string>'))
{%- endmacro %}

{# Typed scalar helpers #}
{% macro json_int(expr, path) -%} cast({{ json_str(expr, path) }} as integer) {%- endmacro %}
{% macro json_dbl(expr, path) -%} cast({{ json_str(expr, path) }} as double) {%- endmacro %}
{% macro json_bool(expr, path) -%} cast({{ json_str(expr, path) }} as boolean) {%- endmacro %}

{# ISO-8601 string such as '2025-05-31T19:00Z' to a UTC timestamp #}
{% macro iso_to_utc(expr) -%}
    {{ return(adapter.dispatch('iso_to_utc')(expr)) }}
{%- endmacro %}
{% macro duckdb__iso_to_utc(expr) -%} cast(timezone('UTC', cast({{ expr }} as timestamptz)) as timestamp) {%- endmacro %}
{# Spark's plain cast rejects ESPN's minute-precision '2024-09-17T16:45Z', so parse explicitly
   (seconds optional) and pin the result to UTC regardless of the session time zone. #}
{% macro databricks__iso_to_utc(expr) -%}
    to_utc_timestamp(to_timestamp({{ expr }}, "yyyy-MM-dd'T'HH:mm[:ss][.SSS]XXX"), current_timezone())
{%- endmacro %}
