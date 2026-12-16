"""Day-1 source checks: can each planned source deliver what the pipeline needs?

Run inside the stack:
    docker compose run --rm airflow-cli -c "python -m ucl.checks.source_checks"

Prints a pass/fail table and writes the details to data/cache/checks/source_checks.json.
Only light, rate-limited requests are made; nothing here bypasses access controls.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import time
from collections import Counter
from dataclasses import asdict, dataclass, field

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ucl.common.config import CACHE_DIR

UA = {"User-Agent": "ucl-lakehouse-source-checks/0.1 (portfolio project)"}
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions"
OPENFOOTBALL = "https://raw.githubusercontent.com/openfootball/champions-league/master/2024-25/cl.txt"
STATSBOMB = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
WIKI_API = "https://en.wikipedia.org/w/api.php"

# Official UEFA totals for the 2024/25 main stage (league phase -> final).
EXPECTED_MATCHES = 189
EXPECTED_TEAMS = 36
EXPECTED_GOALS = 618
SEASON_START, SEASON_END = dt.date(2024, 9, 15), dt.date(2025, 6, 1)


@dataclass
class Check:
    source: str
    passed: bool
    summary: str
    details: dict = field(default_factory=dict)


def _session() -> requests.Session:
    # Retry transient network errors and 429/5xx with exponential backoff.
    retry = Retry(total=5, connect=5, read=3, backoff_factor=1.0, status_forcelist=(429, 500, 502, 503, 504))
    s = requests.Session()
    s.headers.update(UA)
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


SESSION = _session()


def _get(url: str, **kw) -> requests.Response:
    r = SESSION.get(url, timeout=30, **kw)
    r.raise_for_status()
    return r


def check_espn() -> Check:
    # The scoreboard endpoint rejects date ranges, so walk the season one day at a time.
    events: dict[str, dict] = {}
    day = SEASON_START
    while day <= SEASON_END:
        for e in _get(f"{ESPN}/scoreboard", params={"dates": f"{day:%Y%m%d}"}).json().get("events", []):
            events[e["id"]] = e
        day += dt.timedelta(days=1)
        time.sleep(0.25)
    evs = list(events.values())
    teams = {c["team"]["id"] for e in evs for c in e["competitions"][0]["competitors"]}
    goals = sum(int(c["score"]) for e in evs for c in e["competitions"][0]["competitors"])
    final = max(evs, key=lambda e: e["date"])

    summary = _get(f"{ESPN}/summary", params={"event": final["id"]}).json()
    starters = [sum(p.get("starter", False) for p in r["roster"]) for r in summary.get("rosters", [])]
    team_stats = len(summary["boxscore"]["teams"][0]["statistics"])

    passed = (len(evs), len(teams), goals) == (EXPECTED_MATCHES, EXPECTED_TEAMS, EXPECTED_GOALS) and starters == [11, 11]
    return Check(
        "ESPN site API",
        passed,
        f"{len(evs)} matches, {len(teams)} teams, {goals} goals; final {final['name']} has lineups + {team_stats} team stats",
        {
            "matches": len(evs),
            "teams": len(teams),
            "goals": goals,
            "status": dict(Counter(e["status"]["type"]["name"] for e in evs)),
            "final_event_id": final["id"],
        },
    )


def check_openfootball() -> Check:
    text = _get(OPENFOOTBALL).text
    results = [ln for ln in text.splitlines() if re.search(r"\bv\b.*\d+-\d+", ln)]
    passed = len(results) == EXPECTED_MATCHES
    return Check("openfootball (CC0)", passed, f"{len(results)} results in 2024-25/cl.txt", {"matches": len(results)})


def check_statsbomb() -> Check:
    comps = _get(f"{STATSBOMB}/competitions.json").json()
    per_comp: Counter = Counter()
    for c in comps:
        matches = _get(f"{STATSBOMB}/matches/{c['competition_id']}/{c['season_id']}.json").json()
        per_comp[f"{c['competition_name']} ({c['competition_gender']})"] += len(matches)
        time.sleep(0.1)
    total = sum(per_comp.values())
    est_shots = total * 24  # 24 shots/match measured on a sample of event files
    return Check(
        "StatsBomb Open Data",
        total > 3000,
        f"{len(comps)} competition-seasons, {total} matches, ~{est_shots:,} shots (estimate)",
        {"matches": total, "estimated_shots": est_shots, "by_competition": dict(per_comp.most_common())},
    )


def check_clubelo() -> Check:
    try:
        r = requests.get("https://api.clubelo.com/2024-09-16", headers=UA, timeout=20)
        ok = r.ok and r.text.startswith("Rank,Club")
        detail = f"HTTP {r.status_code}"
    except requests.RequestException as exc:
        ok, detail = False, type(exc).__name__
    return Check("ClubElo API", ok, "ratings CSV returned" if ok else f"unreachable ({detail})", {"result": detail})


def check_uefa_coefficients() -> Check:
    page = "2024–25 UEFA Champions League league phase"
    params = {"action": "parse", "page": page, "prop": "wikitext", "format": "json", "formatversion": 2}
    text = _get(WIKI_API, params=params).json()["parse"]["wikitext"]
    start = text.find("==Teams and seeding==")
    section = text[start : text.find("\n==", start + 25)]
    coeffs = re.findall(r"\|\s*([0-9]{1,3}\.[0-9]{3})\b", section)
    return Check(
        "UEFA club coefficients (Wikipedia, CC BY-SA)",
        len(coeffs) == EXPECTED_TEAMS,
        f"{len(coeffs)} of {EXPECTED_TEAMS} league-phase clubs have a 2024 coefficient",
        {"count": len(coeffs)},
    )


def main() -> None:
    checks = []
    for fn in (check_espn, check_openfootball, check_statsbomb, check_clubelo, check_uefa_coefficients):
        try:
            checks.append(fn())
        except Exception as exc:  # report, don't crash the whole run
            checks.append(Check(fn.__name__, False, f"error: {exc!r}"))

    width = max(len(c.source) for c in checks)
    for c in checks:
        print(f"{'PASS' if c.passed else 'FAIL'}  {c.source:<{width}}  {c.summary}")

    out = CACHE_DIR / "checks" / "source_checks.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"run_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "checks": [asdict(c) for c in checks]}
    out.write_text(json.dumps(payload, indent=2))
    print(f"\nDetails written to {out}")


if __name__ == "__main__":
    main()
