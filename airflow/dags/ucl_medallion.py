"""UCL 2024/25 medallion pipeline.

ingest_bronze  each source lands raw records under data/bronze/ (one task per source)
dbt_deps       installs dbt packages once per run
dbt_silver     bronze views + silver models, rendered by Cosmos: one task per model
               (dbt build = model + its tests), grouped by folder
transform      gold placeholder, replaced by dbt gold models on day 4
ml             placeholders, replaced by the simulator and xG model on days 5-6
publish        placeholder for the read-only serving snapshot Superset reads
"""

from __future__ import annotations

import os
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import dag, task, task_group
from cosmos import DbtTaskGroup, ExecutionConfig, ProfileConfig, ProjectConfig, RenderConfig
from cosmos.constants import LoadMode, TestBehavior

INGEST_DEFAULTS = {"retries": 2, "retry_delay": timedelta(minutes=2)}

DBT_PROJECT_DIR = os.environ.get("DBT_PROJECT_DIR", "/opt/airflow/dbt")
DBT_EXECUTABLE = os.environ.get("DBT_EXECUTABLE", "/opt/dbt-venv/bin/dbt")
DBT_TARGET = os.environ.get("DBT_TARGET", "dev")

# DuckDB allows one writer per file, so every dbt task takes the single slot of this pool
# (created by airflow-init). On Databricks the pool is harmless.
DBT_POOL = "duckdb_writer"

PROFILE_CONFIG = ProfileConfig(
    profile_name="ucl_lakehouse",
    target_name=DBT_TARGET,
    profiles_yml_filepath=f"{DBT_PROJECT_DIR}/profiles.yml",
)
PROJECT_CONFIG = ProjectConfig(DBT_PROJECT_DIR, install_dbt_deps=False, copy_dbt_packages=True)
EXECUTION_CONFIG = ExecutionConfig(dbt_executable_path=DBT_EXECUTABLE)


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

    dbt_deps = BashOperator(
        task_id="dbt_deps",
        bash_command=f"cd {DBT_PROJECT_DIR} && {DBT_EXECUTABLE} deps",
        pool=DBT_POOL,
    )

    dbt_silver = DbtTaskGroup(
        group_id="dbt_silver",
        project_config=PROJECT_CONFIG,
        profile_config=PROFILE_CONFIG,
        execution_config=EXECUTION_CONFIG,
        render_config=RenderConfig(
            load_method=LoadMode.DBT_LS,
            select=["path:seeds", "path:models/bronze", "path:models/silver", "path:tests"],
            test_behavior=TestBehavior.BUILD,
            dbt_deps=False,  # packages are installed by airflow-init and the dbt_deps task
            group_nodes_by_folder=True,
            # Tests that read several models (e.g. season totals) become their own tasks
            # and run only once all of their parent models are built.
            should_detach_multiple_parents_tests=True,
        ),
        operator_args={"pool": DBT_POOL, "install_deps": False},
    )

    @task_group(group_id="transform")
    def transform():
        EmptyOperator(task_id="dbt_gold")

    @task_group(group_id="ml")
    def ml():
        EmptyOperator(task_id="tournament_simulator")
        EmptyOperator(task_id="xg_model")

    publish = EmptyOperator(task_id="publish_serving_snapshot")

    ingest_bronze() >> dbt_deps >> dbt_silver >> transform() >> ml() >> publish


ucl_medallion()
