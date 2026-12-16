"""ESPN site API → bronze.

Datasets:
    espn/scoreboard_events  one record per match (scoreboard event object)
    espn/match_summary      one record per match (full summary: rosters, boxscore, key events)

The scoreboard endpoint rejects date ranges, so the season is walked one day at a time.
"""

from __future__ import annotations

import datetime as dt
import logging
import time

from ucl.common import http
from ucl.common.bronze import BronzePartition, IngestionError

log = logging.getLogger(__name__)

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions"
SEASON_START = dt.date(2024, 9, 15)  # league phase opened 17 Sep 2024
SEASON_END = dt.date(2025, 6, 1)  # final on 31 May 2025
EXPECTED_MATCHES = 189
PAUSE_S = 0.25


def fetch_scoreboard_events(start: dt.date = SEASON_START, end: dt.date = SEASON_END) -> list[tuple[dict, str]]:
    events: dict[str, tuple[dict, str]] = {}
    day = start
    while day <= end:
        url = f"{BASE}/scoreboard?dates={day:%Y%m%d}"
        for event in http.get(url).json().get("events", []):
            events[event["id"]] = (event, url)
        day += dt.timedelta(days=1)
        time.sleep(PAUSE_S)
    return sorted(events.values(), key=lambda pair: pair[0]["date"])


def run(force: bool = False) -> dict:
    events_part = BronzePartition("espn", "scoreboard_events")
    summary_part = BronzePartition("espn", "match_summary")
    if events_part.is_complete() and summary_part.is_complete() and not force:
        log.info("ESPN bronze already complete for %s, skipping", events_part.ingest_date)
        return {"skipped": True}

    events = fetch_scoreboard_events()
    if len(events) != EXPECTED_MATCHES:
        raise IngestionError(f"ESPN returned {len(events)} matches, expected {EXPECTED_MATCHES}")
    n_events = events_part.write_records("events", events)
    events_part.mark_complete(records=n_events)

    summaries = []
    for event, _ in events:
        url = f"{BASE}/summary?event={event['id']}"
        summary = http.get(url).json()
        if len(summary.get("rosters", [])) != 2:
            raise IngestionError(f"ESPN summary {event['id']} has no lineups")
        summaries.append((summary, url))
        time.sleep(PAUSE_S)
    n_summaries = summary_part.write_records("summaries", summaries)
    summary_part.mark_complete(records=n_summaries)
    return {"matches": n_events, "summaries": n_summaries}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
