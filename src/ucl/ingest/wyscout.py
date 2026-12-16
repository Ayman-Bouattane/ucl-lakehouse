"""Wyscout public dataset (Pappalardo et al., 2019) → bronze (xG transfer test).

Datasets:
    wyscout/competitions, wyscout/teams, wyscout/matches   reference data
    wyscout/tags, wyscout/event_names                      ID → name mappings (CSV rows)
    wyscout/shots                                          shots incl. direct free kicks and penalties, one part per competition

The archives are downloaded once into data/cache/wyscout/, checked against the MD5
that figshare publishes, and read in memory (never extracted to disk).

Licence: CC BY 4.0. Cite: Pappalardo, L., Cintia, P., Rossi, A. et al. "A public data set of
spatio-temporal match events in soccer competitions". Sci Data 6, 236 (2019).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import zipfile
from pathlib import Path

from ucl.common import http
from ucl.common.bronze import BronzePartition, IngestionError
from ucl.common.config import CACHE_DIR

log = logging.getLogger(__name__)

FIGSHARE_API = "https://api.figshare.com/v2/articles/{}"
ARTICLES = {  # figshare article id per file
    "events.zip": 7770599,
    "matches.zip": 7770422,
    "teams.json": 7765310,
    "competitions.json": 7765316,
    "tags2name.csv": 11743818,
    "eventid2name.csv": 11743836,
}
# Wyscout files direct free kicks and penalties under eventName "Free Kick",
# so a shot is either eventName "Shot" or one of these two sub-events.
SHOT_EVENT_NAME = "Shot"
SET_PIECE_SHOT_SUBEVENTS = {"Free kick shot", "Penalty"}


def is_shot(event: dict) -> bool:
    return event.get("eventName") == SHOT_EVENT_NAME or event.get("subEventName") in SET_PIECE_SHOT_SUBEVENTS
EXPECTED_COMPETITIONS = 7  # 5 leagues 2017/18 + World Cup 2018 + Euro 2016
CACHE = CACHE_DIR / "wyscout"


def _download(name: str) -> tuple[Path, str]:
    """Download one figshare file into the cache (once) and verify its MD5."""
    meta = http.get(FIGSHARE_API.format(ARTICLES[name])).json()
    file = next(f for f in meta["files"] if f["name"] == name)
    expected_md5 = file.get("computed_md5") or file.get("supplied_md5")
    target = CACHE / name
    if not target.exists() or hashlib.md5(target.read_bytes()).hexdigest() != expected_md5:
        CACHE.mkdir(parents=True, exist_ok=True)
        log.info("downloading %s (%.1f MB)", name, file["size"] / 1e6)
        tmp = target.with_suffix(target.suffix + ".tmp")
        with http.get(file["download_url"], stream=True, timeout=300) as r, open(tmp, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
        if hashlib.md5(tmp.read_bytes()).hexdigest() != expected_md5:
            tmp.unlink()
            raise IngestionError(f"{name}: MD5 mismatch")
        tmp.replace(target)
    return target, file["download_url"]


def _json_members(zip_path: Path):
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.filename.endswith(".json"):
                yield Path(info.filename).stem, json.loads(zf.read(info))


def run(force: bool = False) -> dict:
    shot_part = BronzePartition("wyscout", "shots")
    if shot_part.is_complete() and not force:
        log.info("Wyscout bronze already complete for %s, skipping", shot_part.ingest_date)
        return {"skipped": True}

    summary: dict[str, int] = {}
    for name, dataset in (("competitions.json", "competitions"), ("teams.json", "teams")):
        path, url = _download(name)
        part = BronzePartition("wyscout", dataset)
        summary[dataset] = part.write_records(dataset, json.loads(path.read_bytes()), source_url=url)
        part.mark_complete(records=summary[dataset])

    for name, dataset in (("tags2name.csv", "tags"), ("eventid2name.csv", "event_names")):
        path, url = _download(name)
        part = BronzePartition("wyscout", dataset)
        rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
        summary[dataset] = part.write_records(dataset, rows, source_url=url)
        part.mark_complete(records=summary[dataset])

    path, url = _download("matches.zip")
    part = BronzePartition("wyscout", "matches")
    summary["matches"] = 0
    for member, matches in _json_members(path):
        summary["matches"] += part.write_records(member, matches, source_url=url)
    part.mark_complete(records=summary["matches"])

    path, url = _download("events.zip")
    summary["shots"], competitions = 0, 0
    for member, events in _json_members(path):  # e.g. events_England
        shots = [e for e in events if is_shot(e)]
        summary["shots"] += shot_part.write_records(member, shots, source_url=url)
        competitions += 1
        log.info("%s: %d events, %d shots", member, len(events), len(shots))
    if competitions != EXPECTED_COMPETITIONS:
        raise IngestionError(f"events.zip held {competitions} competitions, expected {EXPECTED_COMPETITIONS}")
    shot_part.mark_complete(competitions=competitions, records=summary["shots"], licence="CC BY 4.0")
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
