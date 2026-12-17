"""Both pipelines must import cleanly and keep their shape (Cosmos renders dbt via `dbt ls`)."""

import os
from pathlib import Path

import pytest

airflow = pytest.importorskip("airflow")

DAGS_DIR = Path(os.environ.get("AIRFLOW_DAGS_DIR", Path(__file__).resolve().parents[1] / "airflow" / "dags"))


@pytest.fixture(scope="module")
def dagbag():
    from airflow.models import DagBag

    return DagBag(dag_folder=str(DAGS_DIR))  # LOAD_EXAMPLES is off in the image


def test_no_import_errors(dagbag):
    assert dagbag.import_errors == {}


def test_dev_dag_ends_with_serving_snapshot(dagbag):
    dag = dagbag.get_dag("ucl_medallion")
    snapshot = dag.get_task("publish_serving_snapshot")
    assert snapshot.downstream_list == []
    assert any(t.task_id.startswith("dbt_ml_outputs.") for t in snapshot.upstream_list)
    assert {"ml.tournament_simulator", "ml.xg_model"} <= set(dag.task_ids)


def test_databricks_dag_syncs_bronze_and_skips_snapshot(dagbag):
    dag = dagbag.get_dag("ucl_medallion_databricks")
    assert "sync_bronze_to_databricks" in dag.task_ids
    assert "publish_serving_snapshot" not in dag.task_ids


def test_no_task_group_cycles():
    """Airflow 3.5 refuses DAGs whose task groups depend on each other in a cycle."""
    import warnings

    from airflow.models import DagBag

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        DagBag(dag_folder=str(DAGS_DIR))
    assert not [w for w in caught if "cycle" in str(w.message).lower()]


def test_multi_model_tests_have_their_own_group(dagbag):
    dag = dagbag.get_dag("ucl_medallion")
    detached = [t for t in dag.task_ids if t.endswith("_test") and not t.endswith("_model_build")]
    assert detached and all(".multi_model_tests." in t for t in detached)
