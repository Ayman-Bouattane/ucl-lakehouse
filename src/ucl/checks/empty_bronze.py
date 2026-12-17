"""Create an empty bronze layer so the dbt project can be built without any data (CI).

Raw provider data never goes to git, so CI cannot run the pipeline on real data. Instead it
writes one empty gzipped JSONL file for every bronze dataset the dbt models read (found by
scanning the models for bronze_files('source', 'dataset') calls) and runs `dbt build` on
DuckDB against it. That compiles and executes every model and schema test; the singular
tests that assert facts about the season (tag `needs_data`) are left to the real pipeline.

    python -m ucl.checks.empty_bronze /tmp/empty_bronze
"""

from __future__ import annotations

import gzip
import re
import sys
from pathlib import Path

CALL = re.compile(r"bronze_files\(\s*'([a-z_]+)'\s*,\s*'([a-z_]+)'\s*\)")


def datasets(models_dir: Path) -> set[tuple[str, str]]:
    return {m for f in models_dir.rglob("*.sql") for m in CALL.findall(f.read_text())}


def write(root: Path, models_dir: Path) -> list[str]:
    written = []
    for source, dataset in sorted(datasets(models_dir)):
        part = root / source / dataset / "ingest_date=2000-01-01" / "part-00000.jsonl.gz"
        part.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(part, "wb"):
            pass
        written.append(f"{source}/{dataset}")
    return written


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/empty_bronze")
    models = Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parents[3] / "dbt" / "models")
    done = write(root, models)
    print(f"{len(done)} empty bronze datasets under {root}")
