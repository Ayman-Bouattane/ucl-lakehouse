"""Compare the gold layer between the two dbt targets (DuckDB dev vs Databricks prod).

Runs the same aggregate query on both engines and fails if any value differs, which proves
the cross-database macros produce identical results.

    docker compose run --rm airflow-cli -c "python -m ucl.checks.target_parity"
"""

from __future__ import annotations

import os
import sys

import duckdb
from databricks.sdk import WorkspaceClient

# table -> list of aggregate expressions (portable SQL)
CHECKS: dict[str, list[str]] = {
    "dim_team": ["count(*)", "round(sum(uefa_coefficient_2024), 3)"],
    "dim_player": ["count(*)", "sum(appearances)"],
    "dim_stage": ["count(*)"],
    "fct_match": ["count(*)", "sum(total_goals)", "sum(attendance)", "min(cast(kickoff_utc as string))"],
    "fct_team_match": ["count(*)", "sum(goals_for)", "sum(points)", "round(sum(possession_pct), 1)"],
    "fct_player_match": ["count(*)", "sum(goals)", "sum(case when appeared then 1 else 0 end)"],
    "fct_shot": ["count(*)", "sum(case when is_goal then 1 else 0 end)", "round(sum(distance_m), 1)"],
    "ml_xg__train_statsbomb": ["count(*)", "round(sum(provider_xg), 2)", "round(sum(angle_rad), 1)"],
    "ml_xg__test_wyscout": ["count(*)", "sum(case when is_goal then 1 else 0 end)"],
    "ml_xg__score_ucl": ["count(*)", "round(sum(distance_m), 1)"],
    "fct_knockout_tie": ["count(*)", "sum(team_a_aggregate + team_b_aggregate)"],
    # Simulator outputs: same gold input + same seed on both targets -> same numbers.
    "ml_sim__evaluation": ["count(*)", "round(sum(log_loss), 4)"],
    "ml_sim__round_probabilities": [
        "count(*)",
        "round(sum(case when team_key = 'paris-saint-germain' then p_champion end), 4)",
        "round(sum(p_reach_sf * snapshot_order * coalesce(p_top8, 1)), 4)",
    ],
    "ml_sim__match_predictions": ["count(*)", "round(sum(p_home), 3)"],
    # xG model outputs: same training data (ordered) + same seed -> same model on both targets.
    "ml_xg__shot_predictions": ["count(*)", "round(sum(xg), 2)", "round(sum(xg_logistic), 2)"],
    "ml_xg__evaluation": ["count(*)", "round(sum(log_loss), 4)", "round(sum(roc_auc), 4)"],
    "ml_xg__team_match": ["count(*)", "round(sum(xg), 2)", "sum(case when has_shot_data then 1 else 0 end)"],
    "ml_xg__pitch_grid": ["count(*)", "round(sum(xg), 2)"],
}


def _normalise(v) -> str:
    if v is None:
        return "NULL"
    try:
        return f"{float(v):.3f}"
    except (TypeError, ValueError):
        return str(v).replace("T", " ")[:19]


def main() -> int:
    catalog = os.environ.get("DATABRICKS_CATALOG", "workspace")
    warehouse_id = os.environ["DATABRICKS_HTTP_PATH"].rstrip("/").split("/")[-1]
    w = WorkspaceClient()
    dev = duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True)

    mismatches = 0
    for table, exprs in CHECKS.items():
        select = ", ".join(exprs)
        dev_row = dev.execute(f"select {select} from ucl_gold.{table}").fetchone()
        res = w.statement_execution.execute_statement(
            statement=f"select {select} from {catalog}.ucl_gold.{table}",
            warehouse_id=warehouse_id,
            wait_timeout="50s",
        )
        prod_row = res.result.data_array[0]
        for expr, d, p in zip(exprs, dev_row, prod_row, strict=True):
            ok = _normalise(d) == _normalise(p)
            mismatches += not ok
            print(f"{'OK  ' if ok else 'DIFF'} {table:<24} {expr:<48} dev={_normalise(d):<22} prod={_normalise(p)}")
    print(f"\n{mismatches} mismatch(es)")
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
