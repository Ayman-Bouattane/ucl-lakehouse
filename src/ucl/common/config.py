"""Shared paths and settings, resolved from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("UCL_DATA_DIR", Path(__file__).resolve().parents[3] / "data"))
BRONZE_DIR = DATA_DIR / "bronze"
CACHE_DIR = DATA_DIR / "cache"
WAREHOUSE_DIR = DATA_DIR / "warehouse"

DUCKDB_PATH = Path(os.environ.get("DUCKDB_PATH", WAREHOUSE_DIR / "ucl.duckdb"))
# Read-only copy that Superset queries, so dashboards never lock the dbt writer.
SERVING_DUCKDB_PATH = WAREHOUSE_DIR / "ucl_serving.duckdb"

SEASON = "2024-25"
