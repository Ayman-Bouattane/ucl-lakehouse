"""UCL 2024/25 medallion pipeline.

ingest_bronze  real tasks: each source lands raw records under data/bronze/
transform      placeholders, replaced by dbt (via Cosmos) on days 3-4
ml             placeholders, replaced by the simulator and xG model on days 5-6
publish        placeholder for the read-only serving snapshot Superset reads
"""

from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import dag, task, task_group

INGEST_DEFAULTS = {"retries": 2, "retry_delay": timedelta(minutes=2)}


@dag(
    dag_id="ucl_medallion",
    description="UCL 2024/25: ingest -> bronze -> silver -> gold -> ML -> serving",
    schedule=None,  # season is finished; runs are triggered manually
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    tags=["ucl", "medallion"],
    params={"force": False},  # re-ingest even if today's bronze partition is complete
)
def ucl_medallion():
    @task_group(group_id="ingest_bronze")
    def ingest_bronze():
        # Imports live inside the tasks so DAG parsing stays fast and dependency-free.
        @task(**INGEST_DEFAULTS)
        def ingest_espn(params=None):
            from ucl.ingest import espn

            return espn.run(force=params["force"])

        @task(**INGEST_DEFAULTS)
        def ingest_openfootball(params=None):
            from ucl.ingest import openfootball

            return openfootball.run(force=params["force"])

        @task(**INGEST_DEFAULTS)
        def ingest_uefa_coefficients(params=None):
            from ucl.ingest import uefa_coefficients

            return uefa_coefficients.run(force=params["force"])

        @task(**INGEST_DEFAULTS, execution_timeout=timedelta(hours=2))
        def ingest_statsbomb(params=None):
            from ucl.ingest import statsbomb

            return statsbomb.run(force=params["force"])

        @task(**INGEST_DEFAULTS)
        def ingest_wyscout(params=None):
            from ucl.ingest import wyscout

            return wyscout.run(force=params["force"])

        ingest_espn()
        ingest_openfootball()
        ingest_uefa_coefficients()
        ingest_statsbomb()
        ingest_wyscout()

    @task_group(group_id="transform")
    def transform():
        silver = EmptyOperator(task_id="dbt_silver")
        gold = EmptyOperator(task_id="dbt_gold")
        silver >> gold

    @task_group(group_id="ml")
    def ml():
        EmptyOperator(task_id="tournament_simulator")
        EmptyOperator(task_id="xg_model")

    publish = EmptyOperator(task_id="publish_serving_snapshot")

    ingest_bronze() >> transform() >> ml() >> publish


ucl_medallion()
