# FotMob, Sofascore and WhoScored (Opta) as UCL 2024/25 data sources

Research date: 2026-12-16. All facts come from primary sources: GitHub issues and PRs read with `gh`, library source code, and the sites' own ToS and robots files fetched directly. Items marked **[UNVERIFIED]** come from background knowledge or third-party snippets and were not confirmed in this session. No data was scraped. The only requests to the sites were one GET each for the ToS and robots pages.

## Q1. Coverage of UCL 2024/25 and available fields (shots, xG, coordinates, events)

### Takeaway
All three sites have UCL match pages with shot-level data. The richest event data comes from WhoScored: the full Opta event stream for each match, with x/y, end x/y, goal-mouth y/z and qualifiers. FotMob and Sofascore give shot maps with provider xG and xGOT. A complete, field-by-field coverage audit of all 189 main-competition matches (144 league phase, 16 playoff, 29 R16 to final) plus qualifiers was **not** done for any site, so it is a gap. Spot-checking is needed before committing to a source.

### Cited Findings
**WhoScored (Opta event stream)**
- soccerdata's `WhoScored.read_events()` loads `https://www.whoscored.com/Matches/{id}/Live`. It extracts the JS variable `require.config.params['args'].matchCentreData` and reads its `events` list. Output formats are raw `events`, `spadl`, `atomic-spadl`, or a socceraction `OptaLoader`. — [soccerdata whoscored.py (master)](https://github.com/probberechts/soccerdata/blob/master/soccerdata/whoscored.py)
- Event columns defined in soccerdata: `outcome_type`, `team_id`, `team`, `player_id`, `player`, `x`, `y`, `end_x`, `end_y`, `goal_mouth_y`, `goal_mouth_z`, `blocked_x`, `blocked_y`, `qualifiers` (a list of Opta qualifier dicts), `is_touch`, `is_shot`. — [soccerdata whoscored.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/whoscored.py)
- Because soccerdata converts these events with `socceraction.spadl.opta.convert_to_actions`, they are Opta-format events. Body part and play type live in the Opta qualifiers, not in dedicated columns. — [soccerdata whoscored.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/whoscored.py)
- v1.9.1 added an `event_id` column (issue #941 asked for `eventId` so `related_event_id` can be linked, e.g. shot to assist pass). — [soccerdata releases](https://github.com/probberechts/soccerdata/releases); [issue #941](https://github.com/probberechts/soccerdata/issues/941)
- WhoScored competitions have several "stages". soccerdata's `read_season_stages()` parses a `<select id=...stages>` dropdown and loops over stage IDs (`/Regions/{r}/Tournaments/{t}/Seasons/{s}/Stages/{stage}`). This is the mechanism that would separate the UCL league phase, playoff and knockout stages, and probably the qualifying rounds. — [soccerdata whoscored.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/whoscored.py)
- The UCL is **not** a built-in soccerdata league. The maintainer said: "I don't want to add more leagues… If a non-supported league works out of the box, your lucky". The same answer applied to the Europa League on WhoScored, which users should add through the custom-league config. A user posted the mapping `"INT-Champions League": {"WhoScored": "Europe - Champions League", "FotMob": "INT-Champions League"}`. — [soccerdata #856](https://github.com/probberechts/soccerdata/issues/856); [soccerdata #830](https://github.com/probberechts/soccerdata/issues/830)
- WhoScored does not publish xG in the matchCentreData event stream. **[UNVERIFIED]**: background knowledge only, not checked in this session. If true, xG would have to come from FotMob or Sofascore, or from your own model.

**Sofascore**
- Shot map endpoint: `https://api.sofascore.com/api/v1/event/{match_id}/shotmap`, which returns a `shotmap` list. ScraperFC uses it in `scrape_match_shots`, LanusStats in `get_match_shotmap`. — [ScraperFC sofascore.py](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/sofascore.py); [LanusStats sofascore.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/sofascore.py)
- Other match endpoints used by these libraries: `/event/{id}` (match metadata), `/event/{id}/lineups`, `/event/{id}/graph` (momentum), `/event/{id}/average-positions`, `/event/{id}/player/{pid}/heatmap`, `/event/{id}/player/{pid}/rating-breakdown`, and `/unique-tournament/{tid}/season/{sid}/statistics`. — [LanusStats sofascore.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/sofascore.py)
- Shot coordinates are in a nested `playerCoordinates` object that LanusStats flattens to `x`/`y`. — [LanusStats sofascore.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/sofascore.py)
- Season-aggregate player stat keys include `expectedGoals`, `expectedAssists`, `bigChancesCreated`, `headedGoals`, `leftFootGoals`, `rightFootGoals`, `shotFromSetPiece`, etc. — [ScraperFC sofascore.py](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/sofascore.py)
- **[UNVERIFIED]** Per-shot fields, from background knowledge: `shotType` (goal/save/miss/block/post), `situation` (e.g. regular, assisted, corner, set-piece, fast-break, penalty, free-kick, throw-in-set-piece), `bodyPart`, `goalMouthLocation`, `goalMouthCoordinates`, `blockCoordinates`, `xg`, `xgot`, `time`, `addedTime`, `isHome`, `player{id,name}`. Coordinates are on a 0–100 scale, with x measured from the goal being attacked, so it needs flipping for standard plotting. Confirm on one response before building the schema.
- Sofascore exposes only shots, not a full pass/event stream. There are aggregate passes per player, heatmaps and average positions. **[UNVERIFIED]** beyond the endpoint list above.

**FotMob**
- Shots live in `matchDetails` under `content.shotmap.shots`. Each shot has a nested `onGoalShot` object, which LanusStats renames to goalMouthY/goalMouthZ, plus `teamId` and `keeperId`. The response also has `general.leagueName`, `general.leagueRoundName` and the match date. — [LanusStats fotmob.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/fotmob.py)
- In Nov 2025 a soccerdata user asked for per-shot xG from FotMob match data (issue closed 2025-11-17, before FotMob support was removed). — [soccerdata #897](https://github.com/probberechts/soccerdata/issues/897)
- soccerdata's FotMob reader could scrape **historical** UCL seasons with a custom-league entry, but a user reported (2025-11) that it couldn't fetch the ongoing UCL 2025/26 season. — [soccerdata #856](https://github.com/probberechts/soccerdata/issues/856)
- **[UNVERIFIED]** Per-shot fields, from background knowledge: `x`, `y` (pitch roughly 105×68 units), `expectedGoals`, `expectedGoalsOnTarget`, `shotType` (body part, e.g. RightFoot/LeftFoot/Header), `situation` (RegularPlay, FromCorner, SetPiece, FastBreak, Penalty, FreeKick, ThrowInSetPiece…), `eventType` (Goal/AttemptSaved/Miss/Post), `isBlocked`, `isOnTarget`, `blockedX/Y`, `goalCrossedY/Z`, `period`, `min`, `minAdded`, `playerId`, `isOwnGoal`. The UCL league id on FotMob is 42. FotMob has no full pass event stream publicly.

### Inferences
- For a portfolio project that needs **full event streams** (passes, carries, pressures → xT/VAEP/SPADL), WhoScored is the only one of the three that fits. For **provider xG/xGOT per shot**, it has to be FotMob or Sofascore. Sofascore is the more practical choice (see Q2 and Q3).
- Opta qualifiers on WhoScored cover body part, play type, assisted and big chance. Shots can be linked to their assist pass through `related_event_id`.

### Gaps
- No site's per-match coverage for UCL 2024/25 was verified, including whether qualifying-round matches carry shot maps or events. Qualifier coverage on all three is likely thinner. Recommendation: check one league-phase match, one playoff match and one Q1 qualifier from each site manually.
- Exact coordinate conventions were not confirmed against a live payload. That includes whether Sofascore x runs from the attacked goal, FotMob's pitch units and orientation, and WhoScored's 0–100 Opta scale with y measured from the right touchline.
- Sofascore's `unique-tournament` id for UCL (believed to be 7 **[UNVERIFIED]**) and its 2024/25 season id were not confirmed. The same goes for WhoScored's Region/Tournament/Season/Stage ids.
- mplsoccer docs were not fetched. Its `Pitch(pitch_type='opta'|'custom')` supports these coordinate systems, but that is **[UNVERIFIED]** this session.

## Q2. Access method and anti-bot protections, 2025–2026 breakages

### Takeaway
All three sites tightened anti-bot measures through 2025–2026, so fetching with plain `requests` is no longer reliable on any of them. FotMob added a signed `x-mas` header and Cloudflare. Sofascore added TLS fingerprinting in 2025 and a "challenge" 403 in June 2026. WhoScored sits behind Cloudflare and needs a real browser (seleniumbase/nodriver), with CAPTCHA handling added in July 2026. The open-source scrapers break every few months.

### Cited Findings
**FotMob**
- Oct–Nov 2024: FotMob API calls began requiring an `x-fm-req` header, and soccerdata patched this in v1.8.4 (2024-11-04). — [soccerdata #742](https://github.com/probberechts/soccerdata/issues/742); [PR #745](https://github.com/probberechts/soccerdata/pull/745)
- Later, soccerdata fetched an `x-mas` auth token from a third-party "session cookie server" (a gunicorn service at a hard-coded IP). That server went down in Aug 2025 (it came back) and again on 2026-01-21/22, which broke the scraper. — [soccerdata #863](https://github.com/probberechts/soccerdata/issues/863); [soccerdata #917](https://github.com/probberechts/soccerdata/issues/917)
- Other 2025 FotMob schedule breakages: issues #868 (Aug 2025), #896 (Nov 2025) and #906 (Dec 2025, `KeyError 'matches'`). The v1.9.0 fix switched `read_schedule` to the `fixtures` key. — [soccerdata issue list](https://github.com/probberechts/soccerdata/issues?q=fotmob); [releases](https://github.com/probberechts/soccerdata/releases)
- LanusStats (latest release v2.1.13, 2026-10-03) now requests `https://www.fotmob.com/api/data/{path}` (e.g. `matchDetails?matchId=…`) through **nodriver** "with bypass de Cloudflare", which means FotMob's API is behind Cloudflare as of late 2026. — [LanusStats fotmob.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/fotmob.py); [LanusStats commits](https://github.com/federicorabanos/LanusStats/commits)
- FotMob's robots.txt (fetched 2026-12-16) has `Disallow: /api/*` for `User-agent: *` and explicitly allows `/api/*` only for Googlebot, Qwantbot, Bingbot and AmazonAdBot. — [fotmob.com/robots.txt](https://www.fotmob.com/robots.txt)

**Sofascore**
- May 2025: "Sofascore now uses TLS fingerprinting to detect bots". soccerdata worked around it with the `tls-requests` library (PR #835, released in v1.9.0). — [soccerdata PR #835](https://github.com/probberechts/soccerdata/pull/835)
- Apr 2025: ScraperFC Sofascore functions returned empty frames or JSONDecodeError, and the maintainer said he was not actively working on ScraperFC. — [ScraperFC #60](https://github.com/oseymour/ScraperFC/issues/60)
- June 2026: the API returns `{'error': {'code': 403, 'reason': 'challenge'}}`. The proposed fix (ScraperFC PR #94, still **open/unmerged** when checked) loads the sofascore.com origin page in a real browser (botasaurus) to get session cookies, then fetches the API via XHR with `X-Requested-With: XMLHttpRequest`. The maintainer said he couldn't review it for a while. A Reddit r/algobetting thread reporting the same 403s is cited in the issue. — [ScraperFC #93](https://github.com/oseymour/ScraperFC/issues/93); [ScraperFC PR #94](https://github.com/oseymour/ScraperFC/pull/94)
- ScraperFC now routes all Sofascore calls through `botasaurus_browser_get_json`, a headless browser, and uses `https://api.sofascore.com/api/v1`. — [ScraperFC sofascore.py](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/sofascore.py)
- LanusStats switched Sofascore to a persistent `curl_cffi` session (merged 2026-10-03, PR #49 "sofascore-curl-cffi"). Its code raises `SofaScoreConnectionError` on 403/429 "bot-detection challenge" responses, which may come as Sofascore JSON or as a non-JSON WAF/CDN page. — [LanusStats sofascore.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/sofascore.py); [LanusStats commits](https://github.com/federicorabanos/LanusStats/commits); also [LanusStats #33 "Error 403" (Aug 2025)](https://github.com/federicorabanos/LanusStats/issues/33)
- Direct check (2026-12-16): a plain curl with a Chrome User-Agent to `https://www.sofascore.com/robots.txt` returned HTTP 403 with the JSON body `{"error": {"code": 403, "reason": "Forbidden"}}`. Sofascore blocks non-browser clients even on robots.txt. — direct fetch, this session

**WhoScored**
- Direct check (2026-12-16): plain curl to `whoscored.com/termsofuse` got a **Cloudflare "Sorry, you have been blocked"** page (HTTP 403). WebFetch also got a 403. `robots.txt` was reachable (200) and disallows only `/accounts/`, `/predictions/` and `/users/`. — direct fetch, this session; [whoscored.com/robots.txt](https://www.whoscored.com/robots.txt)
- soccerdata's WhoScored reader uses a Selenium browser and defaults to `headless=False`. Its docs say headful mode "might help to avoid getting blocked". — [soccerdata whoscored.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/whoscored.py); [soccerdata WhoScored docs](https://soccerdata.readthedocs.io/en/latest/reference/whoscored.html)
- July 2025: undetected_chromedriver failed from a Chrome/ChromeDriver version mismatch, and WhoScored returned 502s or empty JSON. soccerdata later dropped undetected_chromedriver. — [soccerdata #861](https://github.com/probberechts/soccerdata/issues/861)
- Apr 2026: `read_schedule()` failed with `JSONDecodeError` in v1.9.0, and the fix "Unwrap JSON wrapped in HTML `<pre>`" shipped in v1.9.1. — [soccerdata #940](https://github.com/probberechts/soccerdata/issues/940); [releases](https://github.com/probberechts/soccerdata/releases)
- July 2026: v1.9.1 added a **seleniumbase CAPTCHA solver** for WhoScored, SoFIFA and FBref (PR #955, merged 2026-07-24). Note that the safety rules for this research consider automated CAPTCHA solving a bot-detection bypass. — [soccerdata PR #955](https://github.com/probberechts/soccerdata/pull/955)
- Aug 2026 (open): `read_season_stages` fails with IndexError when the page is served in a non-English locale. This affects multi-stage competitions like the UCL. — [soccerdata #974](https://github.com/probberechts/soccerdata/issues/974)
- WhoScored is the most frequent issue label in soccerdata (36 issues). — [ecosyste.ms soccerdata issue stats](https://issues.ecosyste.ms/hosts/GitHub/repositories/probberechts%2Fsoccerdata)

**worldfootballR (R)**
- Its FotMob functions had a long run of breakages in 2022–2024, and an issue titled "fotmob functions disapeared" was opened in Aug 2023 (#316). No 2025–2026 FotMob/WhoScored/Sofascore issues showed up in its tracker. — [worldfootballR issues](https://github.com/JaseZiv/worldfootballR/issues?q=fotmob)

### Inferences
- The cat-and-mouse pattern (header tokens → TLS fingerprinting → JS challenges/Cloudflare) means a portfolio pipeline built on these sites should **cache raw responses locally**, scrape each finished season **once**, and treat the scraper as a fragile "extract" step. Because UCL 2024/25 is finished, one throttled pass is enough.
- WhoScored, and now FotMob and Sofascore too, effectively need a real browser, which raises compute cost and slows the pipeline down.
- Bypassing CAPTCHAs or Cloudflare challenges weakens the "good-faith" defence in Q3.

### Gaps
- Whether FotMob's `matchDetails` works for 2024/25 UCL matches right now (Dec 2026), and which token or headers it requires, was not checked.
- No 2025–2026 Medium/Substack/Reddit tutorials scraping these sites for UCL 2024/25 specifically were found within the search budget.

## Q3. Terms of service and a defensible posture for a public repo

### Takeaway
FotMob explicitly forbids scraping and in January 2026 asked soccerdata to remove its scraper, which soccerdata then did. Neither WhoScored's nor Sofascore's ToS text could be retrieved: WhoScored blocked with Cloudflare, and Sofascore's page is client-rendered. The safest public-repo posture is: commit code and derived aggregates or figures only, never commit raw scraped payloads, document provenance, and prefer licensed open data (e.g. StatsBomb Open Data) for anything redistributed. FotMob is the riskiest to name in a public repo.

### Cited Findings
- FotMob ToS (updated October 22, 2026): using its data is prohibited "for any purpose" without written consent, including "scraping, reproduction, redistribution, or commercial purposes". Bots are forbidden for "systematic, regular, or bulk retrieval of data", and the app licence is for "your own personal, non-commercial use". — [fotmob.com/tos.txt](https://www.fotmob.com/tos.txt)
- On 2026-01-22 FotMob opened an issue on soccerdata: "scraping or programmatically accessing FotMob data without prior approval is not permitted under FotMob's Terms of Service… we kindly request that the FotMob data source be removed". The maintainer removed the FotMob scraper in PR #919 (merged 2026-02-01), shipped in v1.9.0. — [soccerdata #918](https://github.com/probberechts/soccerdata/issues/918); [PR #919](https://github.com/probberechts/soccerdata/pull/919); [releases](https://github.com/probberechts/soccerdata/releases)
- FotMob's robots.txt disallows `/api/*` for generic user agents. — [fotmob.com/robots.txt](https://www.fotmob.com/robots.txt)
- soccerdata's own FAQ warns that breaching a site's Terms of Use is a risk where the site prohibits scraping. — [soccerdata FAQ](https://soccerdata.readthedocs.io/en/stable/_sources/faq.rst.txt)
- Sofascore's privacy policy names **Sofa IT d.o.o.** as data controller. Its terms page didn't render its text to the fetcher, and the footer reads "© 2026 Sofascore – All rights reserved". — [Sofascore privacy](https://sofascore.com/no/personvern); [sofascore.com/terms-and-conditions](https://www.sofascore.com/terms-and-conditions)
- A commercial Sofascore scraper listing notes Sofascore does not officially license API access, so the endpoints are unofficial. — [Apify rl1987/sofascore-api-scraper](https://apify.com/rl1987/sofascore-api-scraper.md) (third-party, low authority)
- Stats Perform's published licence terms for Perform content (example: Canadian Premier League "Centre Circle" usage) restrict use to purposes such as "private and non-commercial use". This is an analogy, not WhoScored's own ToS. — [CanPL Centre Circle permitted usage](https://canpl.ca/centre-circle-analysis-permitted-usage); [Stats Perform legal](https://www.statsperform.com/legal/terms-conditions-pro-data-processing/)

### Inferences
- **WhoScored/Opta ownership:** WhoScored's event data is Opta data. WhoScored is owned by Stats Perform, which owns Opta (**[UNVERIFIED]** this session, though widely known). Redistributing raw event files would mean republishing a commercial licensed product. Do not commit `matchCentreData` JSON or event CSVs to GitHub.
- **Defensible posture** (inference, not legal advice):
  1. Commit only scraper code plus a `data/` directory in `.gitignore`. Users run the extraction themselves.
  2. Publish only derived outputs, such as charts, model coefficients and team-level aggregates. Avoid row-level, provider-xG tables.
  3. Rate-limit, cache, and scrape each match once. Do not ship CAPTCHA or Cloudflare bypass code in the public repo.
  4. Say clearly in the README that the data belongs to the providers and the repo is for non-commercial education.
  5. Since FotMob actively enforces its ToS against open-source repos (#918), drop FotMob or make it an optional local adapter. Sofascore, with no confirmed ToS text, or WhoScored, with no ToS text and Opta-owned data, carry similar but less documented risk.
  6. Consider StatsBomb Open Data or another licensed source for the public, reproducible part. Whether StatsBomb Open Data includes UCL 2024/25 was not checked here and is out of scope.

### Gaps
- WhoScored's terms of use text: blocked by Cloudflare, and no cached copy found in search.
- Sofascore's terms and conditions text: client-rendered, and not found in search.
- Legal enforceability differs by jurisdiction (e.g. EU database right, browse-wrap ToS). Not researched.

## Q4. Team and player ID schemes, and cross-source matching

### Takeaway
Each site uses its own internal integer IDs for matches, teams and players, and there is no shared ID. Cross-source matching has to go through a fixture key (date + normalized home/away team names), then within-match player matching by normalized name plus shirt number or minutes. soccerdata's team-name replacement mechanism is an existing pattern for this.

### Cited Findings
- WhoScored URLs carry `Regions/{region_id}/Tournaments/{league_id}/Seasons/{season_id}/Stages/{stage_id}`, and matches use `/Matches/{game_id}`. Events include integer `team_id` and `player_id`. — [soccerdata whoscored.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/whoscored.py)
- Sofascore uses `event/{match_id}`, `unique-tournament/{tournament_id}/season/{season_id}` and `player/{player_id}` integer ids. — [ScraperFC sofascore.py](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/sofascore.py); [LanusStats sofascore.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/sofascore.py)
- FotMob uses `matchId`, `leagues?id={league_id}&season=YYYY/YYYY`, `teamId` and `keeperId`/`playerId`. — [LanusStats fotmob.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/fotmob.py); [soccerdata #742](https://github.com/probberechts/soccerdata/issues/742)
- soccerdata unifies team names across sources with a `TEAMNAME_REPLACEMENTS` config (fixed and unified in v1.8.5) and custom `league_dict` mappings, e.g. `"INT-Champions League": {"WhoScored": "Europe - Champions League", ...}`. — [soccerdata releases](https://github.com/probberechts/soccerdata/releases); [soccerdata #856](https://github.com/probberechts/soccerdata/issues/856)

### Inferences
- Suggested pipeline: (1) build a canonical `match` dimension from one master fixture list keyed on (kickoff date in UTC, home team, away team). (2) Keep a hand-curated `team_xref` with 36 league-phase teams plus qualifier teams, holding each site's team_id. (3) Match players within a match by team + normalized (unidecode, lowercase) name, with shirt number and minutes as tie-breakers, and store `player_xref`.
- Sofascore and FotMob lineups contain shirt numbers, which makes within-match joins reliable. **[UNVERIFIED]**
- A UCL stage-level key (league phase matchday 1–8, playoff, R16, QF, SF, final) should be normalized from the WhoScored "stage", the FotMob `leagueRoundName` and the Sofascore round info.

### Gaps
- No public crosswalk of FotMob, Sofascore and WhoScored player IDs was found within the search budget. Transfermarkt or FBref-based mappings may exist in community repos but were not checked.
