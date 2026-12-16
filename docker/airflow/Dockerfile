FROM apache/airflow:3.4.1-python3.12

# dbt lives in its own virtualenv so its dependencies never fight Airflow's.
# Cosmos calls it through ExecutionConfig(dbt_executable_path=...).
USER root
RUN python -m venv /opt/dbt-venv && chown -R airflow:0 /opt/dbt-venv
USER airflow

COPY --chown=airflow:0 requirements-dbt.txt /tmp/requirements-dbt.txt
RUN /opt/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements-dbt.txt

# Pipeline libraries, installed next to a pinned Airflow so pip cannot upgrade it.
COPY --chown=airflow:0 requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /tmp/requirements.txt
