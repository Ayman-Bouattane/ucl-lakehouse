"""StatsBomb Open Data → bronze (xG training data).

Datasets:
    statsbomb/competitions   competitions.json, one record per competition-season
    statsbomb/matches        one record per match, every competition-season
    statsbomb/shots          one record per Shot event, one part per competition-season

The full event files total ~12 GB, but the xG model only needs shots. Each match's
events are streamed, shots are kept exactly as StatsBomb sends them (plus match_id),
and everything else is discarded. Parts are written per competition-season, so an
interrupted run resumes where it stopped.

Licence: StatsBomb Public Data User Agreement. Research use; the data must not be
redistributed, and published analysis must carry the StatsBomb logo. Bronze stays
local and gitignored.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from ucl.common import http
from ucl.common.bronze import BronzePartition, IngestionError

log = logging.getLogger(__name__)

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
WORKERS = 8
MIN_EXPECTED_MATCHES = 3_900  # 3,961 on 2026-12-16


def _shots_for_match(match_id: int) -> list[tuple[dict, str]]:
    url = f"{BASE}/events/{match_id}.json"
    events = http.get(url, timeout=120).json()
    return [({**e, "match_id": match_id}, url) for e in events if e["type"]["name"] == "Shot"]


def run(force: bool = False) -> dict:
    comp_part = BronzePartition("statsbomb", "competitions")
    match_part = BronzePartition("statsbomb", "matches")
    shot_part = BronzePartition("statsbomb", "shots")
    if shot_part.is_complete() and not force:
        log.info("StatsBomb bronze already complete for %s, skipping", shot_part.ingest_date)
        return {"skipped": True}

    comps_url = f"{BASE}/competitions.json"
    competitions = http.get(comps_url).json()
    comp_part.write_records("competitions", competitions, source_url=comps_url)
    comp_part.mark_complete(records=len(competitions))

    all_matches: list[tuple[dict, str]] = []
    by_comp_season: dict[tuple[int, int], list[int]] = {}
    for c in competitions:
        url = f"{BASE}/matches/{c['competition_id']}/{c['season_id']}.json"
        matches = http.get(url).json()
        all_matches += [(m, url) for m in matches]
        by_comp_season[(c["competition_id"], c["season_id"])] = [m["match_id"] for m in matches]
    if len(all_matches) < MIN_EXPECTED_MATCHES:
        raise IngestionError(f"only {len(all_matches)} StatsBomb matches listed, expected >= {MIN_EXPECTED_MATCHES}")
    match_part.write_records("matches", all_matches)
    match_part.mark_complete(records=len(all_matches))

    total_shots, done = 0, 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for (comp_id, season_id), match_ids in by_comp_season.items():
            part = f"comp{comp_id}_season{season_id}"
            done += 1
            if shot_part.has_part(part) and not force:
                log.info("[%d/%d] %s already landed, skipping", done, len(by_comp_season), part)
                continue
            shots = [s for batch in pool.map(_shots_for_match, match_ids) for s in batch]
            total_shots += shot_part.write_records(part, shots)
            log.info("[%d/%d] %s: %d matches, %d shots", done, len(by_comp_season), part, len(match_ids), len(shots))

    shot_part.mark_complete(competition_seasons=len(by_comp_season), matches=len(all_matches), shots_this_run=total_shots)
    return {"competition_seasons": len(by_comp_season), "matches": len(all_matches), "shots_this_run": total_shots}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
