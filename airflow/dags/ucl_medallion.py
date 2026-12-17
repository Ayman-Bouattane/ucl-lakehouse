"""UCL 2024/25 medallion pipelines, one per dbt target, built from the same factory.

ucl_medallion              DuckDB (dev):  ingest → dbt → ML → publish serving snapshot
ucl_medallion_databricks   Databricks:    ingest → sync bronze to a UC volume → dbt → ML

ingest_bronze  each source lands raw records under data/bronze/ (one task per source;
               skips partitions that are already complete)
dbt            the whole dbt project rendered by Cosmos: one `dbt build` task per model/seed
               (model + its tests), grouped by folder, multi-parent tests as their own tasks
ml             tournament simulator (walk-forward evaluation + Monte Carlo) and xG model
               (trained on StatsBomb, tested on Wyscout, scores UCL 2024/25 shots)
dbt_ml_outputs dbt models over the ML outputs (bronze sources "ml_simulator" / "ml_xg"
               -> gold ml_sim__* / ml_xg__*)
publish        copy gold into the read-only snapshot Superset reads, swapped in atomically
               (DuckDB only; see ucl.serving.snapshot)
"""

from __future__ import annotations

import os
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task, task_group
from cosmos import DbtTaskGroup, ExecutionConfig, ProfileConfig, ProjectConfig, RenderConfig
from cosmos.constants import DbtResourceType, LoadMode, TestBehavior

INGEST_DEFAULTS = {"retries": 2, "retry_delay": timedelta(minutes=2)}

DBT_PROJECT_DIR = os.environ.get("DBT_PROJECT_DIR", "/opt/airflow/dbt")
DBT_EXECUTABLE = os.environ.get("DBT_EXECUTABLE", "/opt/dbt-venv/bin/dbt")

# DuckDB allows one writer per file, so on the dev target every dbt task takes the single
# slot of this pool (created by airflow-init). Databricks handles concurrency itself.
DUCKDB_POOL = "duckdb_writer"

# dbt packages are installed by airflow-init and the dbt_deps task, never while rendering.
PROJECT_CONFIG = ProjectConfig(DBT_PROJECT_DIR, install_dbt_deps=False, copy_dbt_packages=True)
EXECUTION_CONFIG = ExecutionConfig(dbt_executable_path=DBT_EXECUTABLE)


def _multi_model_tests_group(render_config: RenderConfig):
    """Node converter that puts detached tests (tests reading several models) in their own group.

    Workaround for astronomer-cosmos#1469 (open in 1.16.0): with group_nodes_by_folder, Cosmos
    places every detached test in the folder group of whichever node it rendered last. Here that
    put gold relationship tests inside dbt.models.silver, a silver <-> gold task-group cycle that
    Airflow 3.4 warns about and Airflow 3.5 refuses to parse. With BUILD test behaviour only
    detached tests reach a TEST converter, so this changes nothing else.
    """
    from airflow.sdk import TaskGroup
    from cosmos.airflow.graph import create_airflow_task, create_test_task_metadata

    groups: dict[str, TaskGroup] = {}

    def convert(dag, task_group, node, task_id, execution_mode, test_indirect_selection, task_args, on_warning_callback, **_):
        root = task_group
        while root.parent_group is not None and root.parent_group.group_id is not None:
            root = root.parent_group
        if root.group_id not in groups:
            groups[root.group_id] = TaskGroup(group_id="multi_model_tests", parent_group=root, dag=dag)
        meta = create_test_task_metadata(
            task_id,
            execution_mode,
            test_indirect_selection,
            task_args=task_args,
            on_warning_callback=on_warning_callback,
            render_config=render_config,
            node=node,
            enable_owner_inheritance=render_config.enable_owner_inheritance,
        )
        return create_airflow_task(meta, dag, task_group=groups[root.group_id])

    return convert


def build_medallion_dag(dag_id: str, target: str, description: str):
    on_databricks = target == "prod"
    pool = "default_pool" if on_databricks else DUCKDB_POOL

    @dag(
        dag_id=dag_id,
        description=description,
        schedule=None,  # season is finished; runs are triggered manually
        start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
        catchup=False,
        max_active_runs=1,
        max_active_tasks=4 if on_databricks else 16,  # Free Edition: one small serverless warehouse
        tags=["ucl", "medallion", "databricks" if on_databricks else "duckdb"],
        params={"force": False},  # re-ingest even if today's bronze partition is complete
    )
    def medallion():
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

        upstream = ingest_bronze()

        if on_databricks:

            @task(**INGEST_DEFAULTS)
            def sync_bronze_to_databricks():
                from ucl.common import databricks_sync

                return databricks_sync.run()

            upstream = upstream >> sync_bronze_to_databricks()

        dbt_deps = BashOperator(
            task_id="dbt_deps",
            bash_command=f"cd {DBT_PROJECT_DIR} && {DBT_EXECUTABLE} deps",
            pool=pool,
        )

        def dbt_group(group_id: str, select: list[str], exclude: list[str] | None = None) -> DbtTaskGroup:
            render_config = RenderConfig(
                load_method=LoadMode.DBT_LS,
                select=select,
                exclude=exclude or [],
                test_behavior=TestBehavior.BUILD,
                group_nodes_by_folder=True,
                # Tests that read several models (e.g. season totals) become their own tasks
                # and run only once all of their parent models are built.
                should_detach_multiple_parents_tests=True,
            )
            render_config.node_converters = {DbtResourceType.TEST: _multi_model_tests_group(render_config)}
            return DbtTaskGroup(
                group_id=group_id,
                project_config=PROJECT_CONFIG,
                profile_config=ProfileConfig(
                    profile_name="ucl_lakehouse",
                    target_name=target,
                    profiles_yml_filepath=f"{DBT_PROJECT_DIR}/profiles.yml",
                ),
                execution_config=EXECUTION_CONFIG,
                render_config=render_config,
                operator_args={"pool": pool},
            )

        # Everything except the models that read ML outputs (those need the ML tasks first).
        dbt = dbt_group("dbt", ["path:seeds", "path:models", "path:tests"], exclude=["tag:ml_output"])

        @task_group(group_id="ml")
        def ml():
            # Both models read gold from this DAG's target and write their outputs to bronze
            # (sources "ml_simulator" / "ml_xg"). Pool: on DuckDB they must not overlap dbt writes.
            @task(pool=pool, retries=1, execution_timeout=timedelta(minutes=30))
            def tournament_simulator():
                os.environ["UCL_TARGET"] = target
                from ucl.ml import simulator

                return simulator.run()

            @task(pool=pool, retries=1, execution_timeout=timedelta(minutes=30))
            def xg_model():
                os.environ["UCL_TARGET"] = target
                from ucl.ml import xg_model

                return xg_model.run()

            tournament_simulator()
            xg_model()

        tail = upstream >> dbt_deps >> dbt >> ml()

        if on_databricks:

            @task(**INGEST_DEFAULTS)
            def sync_ml_outputs_to_databricks():
                from ucl.common import databricks_sync

                return databricks_sync.run()

            tail = tail >> sync_ml_outputs_to_databricks()

        # ML outputs re-enter the warehouse through bronze -> gold like any other source.
        tail = tail >> dbt_group("dbt_ml_outputs", ["tag:ml_output"])

        if not on_databricks:
            # Superset never opens the dbt file: it reads a copy published after every run.
            @task(pool=pool, retries=1)
            def publish_serving_snapshot():
                from ucl.serving import snapshot

                return snapshot.run()

            tail >> publish_serving_snapshot()

    return medallion()


build_medallion_dag(
    "ucl_medallion",
    target="dev",
    description="UCL 2024/25 on DuckDB: ingest -> bronze -> silver -> gold -> ML -> serving",
)
build_medallion_dag(
    "ucl_medallion_databricks",
    target="prod",
    description="UCL 2024/25 on Databricks: ingest -> UC volume -> bronze/silver/gold Delta -> ML",
)
