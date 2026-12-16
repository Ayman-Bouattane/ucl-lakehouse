"""Read gold tables into pandas from either dbt target.

    dev   DuckDB file (read-only connection)
    prod  Databricks SQL warehouse via the Statement Execution API

Queries are written against the unqualified schema names (ucl_gold.<table>); the catalog
is added for Databricks. Kept to small result sets (gold tables, not raw bronze).
"""

from __future__ import annotations

import os

import pandas as pd


def target() -> str:
    return os.environ.get("UCL_TARGET", os.environ.get("DBT_TARGET", "dev"))


def read_sql(sql: str, target_name: str | None = None) -> pd.DataFrame:
    target_name = target_name or target()
    if target_name == "dev":
        import duckdb

        with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as con:
            return con.execute(sql).df()

    from databricks.sdk import WorkspaceClient
    from databricks.sdk.service.sql import Disposition, Format

    catalog = os.environ.get("DATABRICKS_CATALOG", "workspace")
    warehouse_id = os.environ["DATABRICKS_HTTP_PATH"].rstrip("/").split("/")[-1]
    w = WorkspaceClient()
    res = w.statement_execution.execute_statement(
        statement=sql.replace("ucl_gold.", f"{catalog}.ucl_gold."),
        warehouse_id=warehouse_id,
        wait_timeout="50s",
        disposition=Disposition.INLINE,
        format=Format.JSON_ARRAY,
    )
    if res.status.error:
        raise RuntimeError(res.status.error.message)
    cols = [c.name for c in res.manifest.schema.columns]
    rows = list(res.result.data_array or [])
    chunk = res.result
    while chunk.next_chunk_index is not None:  # results larger than one chunk
        chunk = w.statement_execution.get_statement_result_chunk_n(res.statement_id, chunk.next_chunk_index)
        rows += chunk.data_array or []
    df = pd.DataFrame(rows, columns=cols)
    # The API returns every value as a string; convert columns that are numeric.
    for c in df.columns:
        converted = pd.to_numeric(df[c], errors="coerce")
        if converted.notna().sum() == df[c].notna().sum():
            df[c] = converted
    return df
