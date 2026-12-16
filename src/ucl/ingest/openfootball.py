"""openfootball (CC0) Football.TXT → bronze.

Datasets:
    openfootball/cl_txt    the raw cl.txt file, byte for byte
    openfootball/matches   one parsed record per match

Football.TXT is a text format, so this module does the minimum mechanical parsing
(no renaming, no type cleanup beyond splitting scores) and keeps the raw file next to it.
"""

from __future__ import annotations

import datetime as dt
import logging
import re

from ucl.common import http
from ucl.common.bronze import BronzePartition, IngestionError

log = logging.getLogger(__name__)

URL = "https://raw.githubusercontent.com/openfootball/champions-league/master/2024-25/cl.txt"
EXPECTED_MATCHES = 189
SEASON_START_YEAR = 2024  # Aug-Dec dates are 2024, Jan-Jul dates are 2025

ROUND_RE = re.compile(r"^▪\s*(?P<stage>[^,]+),\s*(?P<round>.+?)\s*$")
DATE_RE = re.compile(r"^\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+(?P<mon>[A-Z][a-z]{2})\s+(?P<day>\d{1,2})(?:\s+(?P<year>\d{4}))?\s*$")
MATCH_RE = re.compile(
    r"^\s+(?:(?P<time>\d{2}:\d{2})\s+)?"
    r"(?P<home>.+?)\s+\((?P<home_cc>[A-Z]{3})\)\s+v\s+"
    r"(?P<away>.+?)\s+\((?P<away_cc>[A-Z]{3})\)\s+"
    r"(?P<score>\d.*?)\s*$"
)
SCORE_RE = re.compile(
    r"^(?:(?P<pen_h>\d+)-(?P<pen_a>\d+)\s+pen\.\s+)?"
    r"(?:"
    r"(?P<aet_h>\d+)-(?P<aet_a>\d+)\s+a\.e\.t\.\s+\((?P<ft_h_aet>\d+)-(?P<ft_a_aet>\d+),\s*(?P<ht_h_aet>\d+)-(?P<ht_a_aet>\d+)\)"
    r"|"
    r"(?P<ft_h>\d+)-(?P<ft_a>\d+)(?:\s+\((?P<ht_h>\d+)-(?P<ht_a>\d+)\))?"
    r")$"
)
MONTHS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def _int(v: str | None) -> int | None:
    return int(v) if v is not None else None


def parse_score(text: str) -> dict:
    m = SCORE_RE.match(text.strip())
    if not m:
        raise IngestionError(f"unparseable score: {text!r}")
    g = m.groupdict()
    if g["aet_h"] is not None:
        return {
            "ft_home": _int(g["ft_h_aet"]), "ft_away": _int(g["ft_a_aet"]),
            "ht_home": _int(g["ht_h_aet"]), "ht_away": _int(g["ht_a_aet"]),
            "aet_home": _int(g["aet_h"]), "aet_away": _int(g["aet_a"]),
            "pen_home": _int(g["pen_h"]), "pen_away": _int(g["pen_a"]),
        }  # fmt: skip
    return {
        "ft_home": _int(g["ft_h"]), "ft_away": _int(g["ft_a"]),
        "ht_home": _int(g["ht_h"]), "ht_away": _int(g["ht_a"]),
        "aet_home": None, "aet_away": None,
        "pen_home": _int(g["pen_h"]), "pen_away": _int(g["pen_a"]),
    }  # fmt: skip


def parse(text: str) -> list[dict]:
    """Parse a Football.TXT season file into one dict per match, in file order."""
    matches: list[dict] = []
    stage = round_ = None
    date: dt.date | None = None
    kickoff: str | None = None
    for line_no, line in enumerate(text.splitlines(), 1):
        if m := ROUND_RE.match(line):
            stage, round_ = m["stage"], m["round"]
            continue
        if m := DATE_RE.match(line):
            month, day = MONTHS[m["mon"]], int(m["day"])
            year = int(m["year"]) if m["year"] else (SEASON_START_YEAR if month >= 8 else SEASON_START_YEAR + 1)
            date, kickoff = dt.date(year, month, day), None
            continue
        if m := MATCH_RE.match(line):
            if date is None or stage is None:
                raise IngestionError(f"line {line_no}: match before any date/round header")
            kickoff = m["time"] or kickoff  # time is only written on the first match of a slot
            matches.append({
                "line_no": line_no, "stage": stage, "round": round_,
                "date": date.isoformat(), "kickoff_local": kickoff,
                "home_team": m["home"].strip(), "home_country": m["home_cc"],
                "away_team": m["away"].strip(), "away_country": m["away_cc"],
                "score_text": m["score"], **parse_score(m["score"]),
            })  # fmt: skip
    return matches


def run(force: bool = False) -> dict:
    raw_part = BronzePartition("openfootball", "cl_txt")
    match_part = BronzePartition("openfootball", "matches")
    if raw_part.is_complete() and match_part.is_complete() and not force:
        log.info("openfootball bronze already complete for %s, skipping", raw_part.ingest_date)
        return {"skipped": True}

    content = http.get(URL).content
    raw_part.write_raw("cl.txt", content)
    raw_part.mark_complete(bytes=len(content), url=URL)

    matches = parse(content.decode("utf-8"))
    if len(matches) != EXPECTED_MATCHES:
        raise IngestionError(f"parsed {len(matches)} matches, expected {EXPECTED_MATCHES}")
    n = match_part.write_records("matches", matches, source_url=URL)
    match_part.mark_complete(records=n, url=URL)
    return {"matches": n}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
