#!/usr/bin/env bash
# Checks run by GitHub Actions (and by `make ci` locally), inside the pipeline's own Airflow
# image, with the repo mounted read-only and no .env, i.e. no credentials and no data:
#   1. pytest: unit tests + both DAGs import cleanly (Cosmos renders dbt with `dbt ls`)
#   2. dbt build on DuckDB over an empty bronze layer: every model and schema test compiles
#      and runs. Tests tagged `needs_data` (season facts such as "189 matches") need the real
#      data and run in the Airflow pipeline instead.
set -euo pipefail
IMAGE="${1:-ucl-lakehouse/airflow:3.4.1}"

docker run --rm --entrypoint bash -v "$PWD":/repo:ro \
  -e AIRFLOW__CORE__LOAD_EXAMPLES=false -e AIRFLOW__CORE__DAGBAG_IMPORT_TIMEOUT=600 \
  "$IMAGE" -euo pipefail -c '
    # Copy only the code (never .env or local data), so dbt and pytest can write next to it
    mkdir -p /tmp/repo/airflow && cd /tmp/repo
    cp -r /repo/src /repo/tests /repo/dbt . && cp -r /repo/airflow/dags airflow/
    rm -rf dbt/target dbt/dbt_packages dbt/logs
    export PYTHONPATH=/tmp/repo/src DBT_PROJECT_DIR=/tmp/repo/dbt DBT_PROFILES_DIR=/tmp/repo/dbt \
           DBT_EXECUTABLE=/opt/dbt-venv/bin/dbt UCL_DATA_DIR=/tmp/data \
           UCL_BRONZE_ROOT=/tmp/data/bronze DUCKDB_PATH=/tmp/data/ci.duckdb DBT_TARGET=dev
    mkdir -p /tmp/data

    echo "::group::dbt deps"
    (cd dbt && $DBT_EXECUTABLE deps)
    echo "::endgroup::"

    echo "::group::Airflow metadata DB (throwaway SQLite)"
    export AIRFLOW_HOME=/tmp/airflow
    airflow db migrate >/dev/null
    echo "::endgroup::"

    echo "::group::pytest"
    python -m pytest -q -p no:cacheprovider tests
    echo "::endgroup::"

    echo "::group::dbt build on empty bronze (DuckDB)"
    python -m ucl.checks.empty_bronze "$UCL_BRONZE_ROOT" dbt/models
    (cd dbt && $DBT_EXECUTABLE build --target dev --exclude tag:needs_data)
    echo "::endgroup::"
  '
