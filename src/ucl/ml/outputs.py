"""Model outputs go back into the lakehouse through bronze, like any other source.

Each output table becomes one bronze dataset (source = the model, e.g. "ml_simulator"), and
dbt exposes it in gold. The source URL points at the MLflow run that produced it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ucl.common.bronze import BronzePartition


def json_records(df: pd.DataFrame) -> list[dict]:
    """DataFrame rows as JSON-safe dicts (numpy scalars -> Python, NaN -> None)."""

    def clean(v):
        if isinstance(v, (list, tuple)):
            return list(v)
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return None
        return v.item() if hasattr(v, "item") else v

    return [{k: clean(v) for k, v in r.items()} for r in df.to_dict(orient="records")]


def write_to_bronze(source: str, frames: dict[str, pd.DataFrame], run_info: dict) -> None:
    """One complete bronze partition per output table; scalar run_info goes in each manifest."""
    manifest = {k: v for k, v in run_info.items() if not isinstance(v, (list, tuple, dict))}
    for dataset, df in frames.items():
        part = BronzePartition(source, dataset)
        n = part.write_records(dataset, json_records(df), source_url=f"mlflow:{run_info.get('mlflow_run_id')}")
        part.mark_complete(records=n, **manifest)
