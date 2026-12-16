FROM apache/superset:6.1.0-py312

# py312 variant: DuckDB 2.x needs Python >= 3.11 (the default 6.1.0 tag is 3.10).
# Drivers: Postgres for Superset's own metadata, DuckDB for the dev gold layer,
# Databricks SQL for the prod gold layer.
# Superset 6.1 runs on SQLAlchemy 1.4: pin it so no driver upgrades it, and use
# databricks-sqlalchemy 1.0.x (the 2.x line requires SQLAlchemy 2 and breaks Superset).
USER root
RUN . /app/.venv/bin/activate && \
    uv pip install --no-cache sqlalchemy==1.4.54 psycopg2-binary \
        duckdb==2.0.1 duckdb-engine==0.17.0 databricks-sqlalchemy==1.0.5
COPY superset_config.py /app/pythonpath/superset_config.py
USER superset
