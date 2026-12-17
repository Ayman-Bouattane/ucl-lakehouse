"""Publish the read-only serving snapshot that Superset queries.

DuckDB allows one writer per file, so dashboards never open the dbt working file
(ucl.duckdb). Instead the DAG's last task copies the gold layer into a fresh file and
swaps it in atomically (write to a temp file, then rename over the old snapshot), so a
dashboard either sees the previous snapshot or the new one, never a half-written file.

What goes in:
  ucl_gold.*           every gold table except the ML feature tables (model inputs with
                       StatsBomb/Wyscout training rows; dashboards don't need them)
  serving_meta.snapshot_info
                       one row: when it was published and the row count of each table

DuckDB returns HUGEINT (128-bit) for sums of integers where Databricks returns BIGINT; those
columns are cast to BIGINT here so the served types match the prod target (values are
match/season counts, far below 2^63).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from ucl.common.config import DUCKDB_PATH, SERVING_DUCKDB_PATH

GOLD = "ucl_gold"
# Model inputs, not reporting tables: the training/test sets hold third-party shot data.
EXCLUDED = {"ml_xg__train_statsbomb", "ml_xg__test_wyscout", "ml_xg__score_ucl"}


def _select_list(con: duckdb.DuckDBPyConnection, table: str) -> str:
    cols = con.execute(
        """
        select column_name, data_type from duckdb_columns()
        where database_name = 'src' and schema_name = ? and table_name = ? order by column_index
        """,
        [GOLD, table],
    ).fetchall()
    return ", ".join(
        f'cast("{name}" as bigint) as "{name}"' if dtype in ("HUGEINT", "UHUGEINT") else f'"{name}"'
        for name, dtype in cols
    )


def run(source: Path | str = DUCKDB_PATH, target: Path | str = SERVING_DUCKDB_PATH) -> dict:
    source, target = Path(source), Path(target)
    tmp = target.with_name(target.name + ".tmp")
    tmp.unlink(missing_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(tmp))
    try:
        con.execute(f"attach '{source}' as src (read_only)")
        tables = [
            t
            for (t,) in con.execute(
                """
                select table_name from duckdb_tables()
                where database_name = 'src' and schema_name = ? order by table_name
                """,
                [GOLD],
            ).fetchall()
            if t not in EXCLUDED
        ]
        if not tables:
            raise RuntimeError(f"no tables in {GOLD} of {source}: run dbt first")

        con.execute(f"create schema {GOLD}")
        counts = {}
        for t in tables:
            con.execute(f"create table {GOLD}.{t} as select {_select_list(con, t)} from src.{GOLD}.{t}")
            counts[t] = con.execute(f"select count(*) from {GOLD}.{t}").fetchone()[0]
            expected = con.execute(f"select count(*) from src.{GOLD}.{t}").fetchone()[0]
            if counts[t] != expected:
                raise RuntimeError(f"{t}: copied {counts[t]} rows, source has {expected}")

        published_at = datetime.now(timezone.utc).replace(microsecond=0)
        con.execute("create schema serving_meta")
        con.execute(
            "create table serving_meta.snapshot_info as select ?::timestamp as published_at_utc, "
            "?::varchar as source_file, ?::integer as n_tables, ?::json as row_counts",
            [published_at.replace(tzinfo=None), source.name, len(tables), json.dumps(counts)],
        )
        con.execute("detach src")
        con.execute("checkpoint")
    finally:
        con.close()

    os.replace(tmp, target)  # atomic on the same filesystem
    return {"snapshot": str(target), "published_at_utc": published_at.isoformat(), "tables": counts}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
