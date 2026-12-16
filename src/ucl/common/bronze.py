"""Bronze layer writer.

Layout (append-only, one partition per ingestion day):

    data/bronze/<source>/<dataset>/ingest_date=YYYY-MM-DD/<part>.jsonl.gz
    data/bronze/<source>/<dataset>/ingest_date=YYYY-MM-DD/_SUCCESS.json

Every JSONL line is an envelope around the record exactly as the source sent it:

    {"_source": ..., "_dataset": ..., "_source_url": ..., "_ingested_at": ..., "payload": {...}}

Keeping the payload untouched means silver can always be rebuilt from bronze,
and both DuckDB (read_json) and Databricks (read_files) can read the same files.
A partition only counts as complete once _SUCCESS.json exists; files are written
to a temp name and renamed, so a crashed run never leaves a half-written part.
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
import logging
import os
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ucl.common.config import BRONZE_DIR

log = logging.getLogger(__name__)


def utc_now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


@dataclass
class BronzePartition:
    source: str
    dataset: str
    ingest_date: dt.date = field(default_factory=lambda: dt.datetime.now(dt.UTC).date())
    root: Path = BRONZE_DIR

    @property
    def path(self) -> Path:
        return self.root / self.source / self.dataset / f"ingest_date={self.ingest_date.isoformat()}"

    @property
    def success_marker(self) -> Path:
        return self.path / "_SUCCESS.json"

    def is_complete(self) -> bool:
        return self.success_marker.exists()

    def has_part(self, part: str) -> bool:
        return (self.path / f"{part}.jsonl.gz").exists()

    def write_records(
        self, part: str, records: Iterable[dict | tuple[dict, str]], *, source_url: str | None = None
    ) -> int:
        """Write payloads as enveloped JSONL (gzip). Returns the number of records.

        Each item is either a payload dict, or a (payload, source_url) tuple when
        records in one part come from different URLs.
        """
        self.path.mkdir(parents=True, exist_ok=True)
        final = self.path / f"{part}.jsonl.gz"
        tmp = final.with_name(f".{final.name}.tmp")
        ingested_at = utc_now()
        n = 0
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            for rec in records:
                payload, url = rec if isinstance(rec, tuple) else (rec, source_url)
                envelope = {
                    "_source": self.source,
                    "_dataset": self.dataset,
                    "_source_url": url,
                    "_ingested_at": ingested_at,
                    "payload": payload,
                }
                fh.write(json.dumps(envelope, ensure_ascii=False, separators=(",", ":")) + "\n")
                n += 1
        os.replace(tmp, final)
        log.info("bronze %s/%s/%s: %d records", self.source, self.dataset, final.name, n)
        return n

    def write_raw(self, filename: str, content: bytes) -> Path:
        """Keep a source file byte-for-byte (for formats that need parsing, e.g. text)."""
        self.path.mkdir(parents=True, exist_ok=True)
        final = self.path / filename
        tmp = final.with_name(f".{final.name}.tmp")
        tmp.write_bytes(content)
        os.replace(tmp, final)
        return final

    def mark_complete(self, **manifest) -> None:
        manifest = {"source": self.source, "dataset": self.dataset, "completed_at": utc_now(), **manifest}
        self.success_marker.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
        log.info("bronze %s/%s complete: %s", self.source, self.dataset, manifest)


class IngestionError(RuntimeError):
    """Raised when a source delivers something that fails the ingestion contract."""
