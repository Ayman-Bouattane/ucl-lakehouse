"""UCL 2024/25 medallion pipeline.

Day-1 skeleton: every step is an EmptyOperator so the DAG graph shows the
target shape. Each placeholder is replaced by the real task as it is built
(ingestion on day 2, dbt via Cosmos on days 3-4, ML on days 5-6).
"""

from __future__ import annotations

import pendulum
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import dag, task_group


@dag(
    dag_id="ucl_medallion",
    description="UCL 2024/25: ingest -> bronze -> silver -> gold -> ML -> serving",
    schedule=None,  # season is finished; runs are triggered manually
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    tags=["ucl", "medallion"],
)
def ucl_medallion():
    @task_group(group_id="ingest_bronze")
    def ingest_bronze():
        for source in ("espn", "openfootball", "statsbomb", "wyscout", "clubelo"):
            EmptyOperator(task_id=f"ingest_{source}")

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
