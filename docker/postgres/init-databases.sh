#!/bin/bash
# Runs once, on first start of an empty Postgres volume.
# Airflow uses the default database ($POSTGRES_DB); Superset gets its own.
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-SQL
    CREATE DATABASE superset;
SQL
