"""2024 UEFA club coefficients for the 36 league-phase clubs → bronze.

Source: the "Teams and seeding" table of Wikipedia's
"2024–25 UEFA Champions League league phase" article (CC BY-SA 4.0).
The exact page revision is recorded with every record so the numbers are reproducible.

Datasets:
    uefa_coefficients/wikitext   the raw API response for that revision
    uefa_coefficients/clubs      one parsed record per club (pot, team, country, coefficient)
"""

from __future__ import annotations

import json
import logging
import re

from ucl.common import http
from ucl.common.bronze import BronzePartition, IngestionError

log = logging.getLogger(__name__)

API = "https://en.wikipedia.org/w/api.php"
PAGE = "2024–25 UEFA Champions League league phase"
EXPECTED_CLUBS = 36

POT_RE = re.compile(r"^\|\+\s*Pot\s+(\d)")
TEAM_RE = re.compile(r"fbaicon\|(?P<cc>[A-Z]{3})\}\}\s*\[\[(?P<article>[^\]|]+)(?:\|(?P<label>[^\]]+))?\]\](?P<rest>.*)$")
COEFF_RE = re.compile(r"^\|\s*(?P<coeff>\d{1,3}\.\d{3})\s*$")
NOTE_RE = re.compile(r"Cref2\|([A-Z]{2})")


def parse_seeding_table(wikitext: str) -> list[dict]:
    start = wikitext.find("==Teams and seeding==")
    if start < 0:
        raise IngestionError("'Teams and seeding' section not found")
    section = wikitext[start : wikitext.find("\n==", start + 25)]

    clubs, pot, pending = [], None, None
    for line in section.splitlines():
        if m := POT_RE.match(line):
            pot = int(m[1])
        elif m := TEAM_RE.search(line):
            pending = {
                "pot": pot,
                "country_code": m["cc"],
                "wiki_article": m["article"].strip(),
                "team_name": (m["label"] or m["article"]).strip(),
                "seeding_note": (NOTE_RE.search(m["rest"]) or [None, None])[1],
            }
        elif (m := COEFF_RE.match(line)) and pending:
            clubs.append({**pending, "coefficient": float(m["coeff"])})
            pending = None
    return clubs


def run(force: bool = False) -> dict:
    raw_part = BronzePartition("uefa_coefficients", "wikitext")
    club_part = BronzePartition("uefa_coefficients", "clubs")
    if raw_part.is_complete() and club_part.is_complete() and not force:
        log.info("UEFA coefficients bronze already complete for %s, skipping", raw_part.ingest_date)
        return {"skipped": True}

    params = {"action": "parse", "page": PAGE, "prop": "wikitext|revid", "format": "json", "formatversion": 2}
    resp = http.get(API, params=params)
    body = resp.json()["parse"]
    revid = body["revid"]
    permalink = f"https://en.wikipedia.org/w/index.php?oldid={revid}"
    raw_part.write_raw(f"wikitext_rev{revid}.json", json.dumps(body, ensure_ascii=False).encode())
    raw_part.mark_complete(revid=revid, url=permalink, licence="CC BY-SA 4.0")

    clubs = parse_seeding_table(body["wikitext"])
    if len(clubs) != EXPECTED_CLUBS or {c["pot"] for c in clubs} != {1, 2, 3, 4}:
        raise IngestionError(f"parsed {len(clubs)} clubs across pots {sorted({c['pot'] for c in clubs})}")
    for c in clubs:
        c["wiki_revid"] = revid
    n = club_part.write_records("clubs", clubs, source_url=permalink)
    club_part.mark_complete(records=n, revid=revid, url=permalink, licence="CC BY-SA 4.0")
    return {"clubs": n, "revid": revid}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
