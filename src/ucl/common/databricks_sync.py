"""Mirror the local bronze layer into a Unity Catalog volume, for the Databricks dbt target.

    data/bronze/<source>/<dataset>/ingest_date=.../<file>
      → /Volumes/<catalog>/ucl_bronze/landing/<source>/<dataset>/ingest_date=.../<file>

Creates the schema and the managed volume on first run. Files already present with the same
size are skipped, so re-runs only upload new partitions. Credentials come from the standard
DATABRICKS_HOST / DATABRICKS_TOKEN environment variables (read by databricks-sdk).
"""

from __future__ import annotations

import logging
import os

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound, ResourceAlreadyExists
from databricks.sdk.service.catalog import VolumeType

from ucl.common.config import BRONZE_DIR

log = logging.getLogger(__name__)

SCHEMA = "ucl_bronze"
VOLUME = "landing"


def volume_root(catalog: str) -> str:
    return f"/Volumes/{catalog}/{SCHEMA}/{VOLUME}"


def ensure_volume(w: WorkspaceClient, catalog: str) -> None:
    # Look before creating: Unity Catalog answers a duplicate create with a plain BadRequest
    # ("Schema ... already exists"), not ResourceAlreadyExists, so catching alone isn't enough.
    try:
        w.schemas.get(f"{catalog}.{SCHEMA}")
    except NotFound:
        try:
            w.schemas.create(name=SCHEMA, catalog_name=catalog, comment="UCL lakehouse: bronze layer")
            log.info("created schema %s.%s", catalog, SCHEMA)
        except ResourceAlreadyExists:  # created concurrently
            pass
    try:
        w.volumes.read(f"{catalog}.{SCHEMA}.{VOLUME}")
    except NotFound:
        try:
            w.volumes.create(
                catalog_name=catalog, schema_name=SCHEMA, name=VOLUME, volume_type=VolumeType.MANAGED,
                comment="Raw bronze files mirrored from the local pipeline",
            )
            log.info("created volume %s", volume_root(catalog))
        except ResourceAlreadyExists:
            pass


def _remote_size(w: WorkspaceClient, path: str) -> int | None:
    try:
        return w.files.get_metadata(path).content_length
    except NotFound:
        return None


def run() -> dict:
    if not (os.environ.get("DATABRICKS_HOST") and os.environ.get("DATABRICKS_TOKEN")):
        log.warning("DATABRICKS_HOST / DATABRICKS_TOKEN not set: skipping bronze sync")
        return {"skipped": True}

    catalog = os.environ.get("DATABRICKS_CATALOG", "workspace")
    w = WorkspaceClient()
    ensure_volume(w, catalog)
    root = volume_root(catalog)

    uploaded = skipped = bytes_sent = 0
    for local in sorted(BRONZE_DIR.rglob("*")):
        if not local.is_file() or local.name.startswith(".") or local.name == ".gitkeep":
            continue
        remote = f"{root}/{local.relative_to(BRONZE_DIR).as_posix()}"
        size = local.stat().st_size
        if _remote_size(w, remote) == size:
            skipped += 1
            continue
        with open(local, "rb") as fh:
            w.files.upload(remote, fh, overwrite=True)
        uploaded += 1
        bytes_sent += size
        log.info("uploaded %s (%.1f KB)", remote, size / 1024)

    summary = {"volume": root, "uploaded": uploaded, "unchanged": skipped, "mb_sent": round(bytes_sent / 1e6, 1)}
    log.info("bronze sync done: %s", summary)
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
