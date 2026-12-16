# FBref, Understat, soccerdata (and similar wrappers) as data sources for UCL 2024/25 — state as of December 2026

Research date: 2026-12-16. Method: web search, GitHub/PyPI metadata (via `gh` / PyPI JSON), reading soccerdata source code on `master`, and a handful of single, non-bulk HTTP requests to verify endpoints (FBref, ClubElo, ESPN, Understat). No scraping beyond about 10 individual requests.

**Big access caveat:** every direct request to fbref.com and sports-reference.com from this environment (including `robots.txt`, `bot-traffic.html`, `data_use.html` and the UCL 2024/25 fixtures page) returned **HTTP 403 with a Cloudflare "Just a moment..." interactive challenge**. web.archive.org was not reachable from this tool either. So no FBref page content could be checked first-hand. Statements about what FBref pages currently show come from secondary sources and are marked as such.

## 1. FBref: what it holds for UCL 2024/25, the January 2026 advanced-stats removal, rate limits, Cloudflare and terms

### Takeaway
FBref still hosts the UCL (comp id `8`) with fixtures, results, match reports and lineups. However, on **20 January 2026** Sports Reference removed all Opta/Stats Perform-sourced advanced data, retroactively and site-wide. Secondary sources say xG columns and advanced tables (passing, GCA, defence, possession, advanced GK) are no longer shown for any season, which would include 2024/25; basic stats (goals, shots, shots on target, cards, minutes) remain. As of December 2026 the site sits behind a Cloudflare interactive challenge. Sports Reference also limits FBref to about 10 requests per minute, with blocks of up to a day, and its policies are restrictive about bulk scraping and redistribution. FBref is therefore weak as the primary source for an xG-based UCL 2024/25 project.

### Cited Findings
**The removal (date, cause, scope)**
- Advanced statistics were removed from FBref on **20 January 2026**. Sports Reference said its (unnamed) advanced-data provider ended FBref's access and required that data to be deleted. Stathead was affected too. The source blog post is `sports-reference.com/blog/2026/01/fbref-stathead-data-update/`. — [withqwerty/football-docs: fbref.md](https://github.com/withqwerty/football-docs/blob/main/docs/free-sources/fbref.md) (the primary post returned 403 to direct fetch from here)
- Per that page, FBref squad pages no longer show xG columns, Passing, Pass Types, Goal and Shot Creation, Defensive Actions, Possession (touches, carries, take-ons) or advanced goalkeeping. It says advanced metrics "existed from 2017/18 until January 2026 and are no longer served". — [football-docs fbref.md](https://github.com/withqwerty/football-docs/blob/main/docs/free-sources/fbref.md)
- What remains, per the same page: Sports Reference will keep presenting historic *basic* data. Any future advanced data will be "on a dramatically smaller scale". Team season tables still available: Standard, Goalkeeping, Shooting (shots, shots on target), Playing Time, Miscellaneous. — [football-docs fbref.md](https://github.com/withqwerty/football-docs/blob/main/docs/free-sources/fbref.md)
- A Substack post dated 22 January 2026 says FBref removed "all the Advanced Stats provided by Stats Perform by Opta" and announced it "this week". — [Ricardo Heredia, "Farewell FBref Advanced Stats"](https://ricardoheredia.substack.com/p/farewell-fbref-advanced-stats-when)
- Aggregator and blog coverage agrees: Stats Perform (Opta) ended its data agreement with Sports Reference. One report says Sports Reference disputes the alleged breach Stats Perform cited (secondary and unverified). Basic historical stats and results remain. — [Liam Henshaw, "Where to find football data in 2026"](https://www.liamhenshaw.com/writing/where-to-find-football-data); [statpair, Best xG websites 2026](https://statpair.com/blog/best-xg-websites-2026-comparison); [footyapps FBref alternatives](https://footyapps.com/guide/fbref-alternatives). These are lower-quality secondary sources. Some, such as bestbettingsites, headline it as "FBref Is Gone", which overstates it: [bestbettingsites](https://www.bestbettingsites.com/blog/fbref-alternatives-sports-bettors.html).
- No source found reports that the data was restored as of December 2026. — same search results as above.

**UCL coverage on FBref (structure)**
- UCL is FBref competition id `8` (history URL `https://fbref.com/en/comps/8/history/Champions-League-Seasons`). The UEFA Women's Champions League is comp `181` and the Europa League is comp `19`. — [ScraperFC comps.yaml](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/comps.yaml)
- soccerdata's FBref reader exposes `read_schedule`, `read_team_season_stats`, `read_team_match_stats`, `read_player_season_stats`, `read_player_match_stats`, `read_lineup(match_id)` and `read_events(match_id)`. There is **no** shot-event reader in the current docs. — [soccerdata FBref docs](https://soccerdata.readthedocs.io/en/latest/datasources/FBref.html)
- soccerdata's FBref schedule parser still maps `xG` / `xG.1` to `home_xg` / `away_xg` (fbref.py around line 667 on master). The code still expects those columns where present, but this does not prove FBref still serves them. — [soccerdata fbref.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/fbref.py)
- FBref was serving current-season pages in 2026. For example, a 2025-2026 U19 DFB Youth League squad page with an 8-hex squad ID appeared in search results. — [fbref.com/en/squads/e2bede9e/...](https://fbref.com/en/squads/e2bede9e/Dusseldorf-U19-Stats)

**Rate limits, Cloudflare, blocking**
- The Sports Reference bot policy says FBref and Stathead block users who send "more often than ten requests in a minute", regardless of bot type or pages accessed. Violators' sessions go to "jail" for up to a day. Other SR sites allow 20 per minute. — [Bot/Scraping/Crawler Traffic on Sports-Reference.com Sites (mirror)](https://aws.sports-reference.com/bot-traffic.html) (via search snippet; the page's "last updated" line shows no year)
- football-docs recommends about 10 requests per minute max, a `time.sleep(6)` between requests, and local caching. — [football-docs fbref.md](https://github.com/withqwerty/football-docs/blob/main/docs/free-sources/fbref.md)
- soccerdata's FBref reader currently uses `self.rate_limit = 7` (seconds between requests, about 8.5 per minute). — [soccerdata fbref.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/fbref.py)
- Cloudflare check (first-hand, 2026-12-16): plain `curl` to the UCL 2024/25 fixtures URL and to `fbref.com/robots.txt` returned 403 with `<title>Just a moment...</title>`, `cType: 'interactive'` and `challenges.cloudflare.com` scripts. That means a JS/Turnstile challenge sits in front of the whole site. — direct request to `https://fbref.com/en/comps/8/2024-2025/schedule/2024-2025-Champions-League-Scores-and-Fixtures`
- soccerdata had to add a Selenium-based Cloudflare bypass for FBref in v1.9.0 (April 2026), then a SeleniumBase CAPTCHA solver for FBref, WhoScored and SoFIFA in v1.9.1 (July 2026). Open issue **#967 "CAPTCHA error on FBref"** (opened 5 August 2026) is still unresolved. — [soccerdata releases](https://github.com/probberechts/soccerdata/releases); [soccerdata open issues](https://github.com/probberechts/soccerdata/issues?q=is%3Aissue+is%3Aopen)

**Terms of use and redistribution**
- Sports Reference splits its rules into a Data Use policy (`sports-reference.com/data_use.html`), a Bot Traffic policy (`/bot-traffic.html`) and full Terms of Use (`/termsofuse.html`). — [SR FAQ: Sports Reference and Data Use](https://faq.sports-reference.com/portal/en/kb/articles/sports-r)
- The text of the data use policy and terms could not be read: 403 Cloudflare from here, and sportsreference.com did not resolve. See Gaps.

### Inferences
- For UCL 2024/25 on FBref, expect fixtures and results, match report pages with lineups, scorers and cards, and basic team and player match stats (goals, assists, shots, shots on target, minutes, cards). Do **not** expect xG, npxG, xAG, the per-match shot table with xG, or the advanced passing, possession and defensive tables. This is an inference from the site-wide removal; it was not checked on a 2024/25 UCL page directly.
- Because the deletion was demanded by the provider, it is very unlikely that historical xG will come back on FBref. Old local caches (for example soccerdata cache files made before 20 January 2026) are the only FBref-derived source of 2024/25 UCL xG. Redistributing them in a public repo would raise licensing concerns, since the data is Opta's.
- For a public portfolio repo, the safest pattern is: do not commit raw FBref HTML or tables, commit only code plus derived and aggregated features, cache locally, and stay under 10 requests per minute. A full UCL 2024/25 crawl is roughly 189 matches (the league phase has 144 matches, plus 16 knockout play-offs, 30 Round of 16 to semi-final legs, and the final; worth checking the count). At 6 to 7 seconds per request that is about 20 to 25 minutes of match-report requests, which is feasible but needs a working Cloudflare/Selenium setup.
- The Cloudflare interactive challenge means plain `requests` or `pandas.read_html` pipelines will fail. Any FBref ingestion needs a real browser (SeleniumBase or Playwright), which adds fragility for CI and reproducibility.

### Gaps
- **Not verified first-hand:** whether the 2024/25 UCL fixtures table and match reports still show an xG column or a shots table post-removal (Cloudflare blocked the fetch, and archive.org was not reachable from this tool). Recommend a manual browser check of `fbref.com/en/comps/8/2024-2025/schedule/...` and one match report.
- The exact wording of the Sports Reference January 2026 blog post (it is cited secondhand via football-docs; the primary returned 403). Whether the data provider is named in the post: football-docs says it is unnamed, while secondary blogs name Stats Perform/Opta.
- The exact text of the SR Data Use policy and Terms of Use on scraping, redistribution and AI/ML use could not be retrieved. From prior knowledge (**unverified in this session**), SR's data use page has historically allowed personal and non-commercial use with attribution, and prohibited bulk scraping, building competing databases and redistributing large data sets. Confirm manually before publishing any FBref-derived data.
- Whether FBref added any new, non-Opta advanced data after January 2026 (it promised "a dramatically smaller scale"); nothing found.

## 2. Understat: does it cover the Champions League?

### Takeaway
**No.** Understat covers only six domestic leagues: EPL, La Liga, Bundesliga, Serie A, Ligue 1 and the Russian Premier League (RFPL), from 2014/15. It has no Champions League or other cup competitions, so it cannot supply UCL 2024/25 xG or shot data. It can at most give domestic-league xG for the UCL clubs from those six leagues (as team-strength features).

### Cited Findings
- Understat covers EPL, La Liga, Bundesliga, Serie A, Ligue 1 and RFPL, with seasons from 2014/15. Third-party wrappers list the same six leagues and say others are not available. — [worldfootballR "extract understat data" vignette](https://jaseziv.github.io/worldfootballR/articles/extract-understat-data.html); [penaltyblog Understat scraper docs](https://penaltyblog.readthedocs.io/en/latest/scrapers/understat.html); [soccerdata Understat docs](https://soccerdata.readthedocs.io/en/latest/datasources/Understat.html)
- soccerdata's built-in `LEAGUE_DICT` gives Understat identifiers only for the five big leagues ("EPL", "La liga", "Bundesliga", "Serie A", "Ligue 1"). No international or UEFA competition has an Understat key. — [soccerdata _config.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/_config.py)
- soccerdata moved its Understat reader to new JSON endpoints in v1.9.0 (April 2026) and fixed assist player IDs in v2026.43.0 (October 2026). So the Understat reader is maintained and working for domestic leagues. — [soccerdata releases](https://github.com/probberechts/soccerdata/releases)
- First-hand check (2026-12-16): plain `curl` to `understat.com/`, `/league/EPL/2024` and `/league/Champions_League` all returned an identical 26,719-byte page with only an `errors.css` link. That looks like a bot or error shell, so it neither confirms nor refutes a UCL page. Understat appears to block or alter responses for non-browser clients. — direct requests to understat.com

### Inferences
- For a UCL model, Understat's domestic 2024/25 xG for 5 of the 6 leagues (no RFPL clubs in UCL 2024/25) can serve as pre-match team-strength features for most UCL participants. It cannot cover clubs from other leagues, for example the Netherlands, Portugal, Scotland, Belgium, Austria, Czechia, Croatia, Serbia, Switzerland, Ukraine and Slovakia.

### Gaps
- No official Understat page listing coverage could be fetched from here. The six-league list rests on multiple consistent third-party docs.

## 3. soccerdata (probberechts/soccerdata): sources, UCL support, breakage, version; plus ScraperFC, LanusStats, worldfootballR

### Takeaway
The latest soccerdata release is **2026.43.0 (19 October 2026)**; the project has switched to automated weekly CalVer releases. It wraps **8 sources**: ClubElo, ESPN, FBref, MatchHistory (football-data.co.uk), Sofascore, SoFIFA, Understat and WhoScored. **FotMob was removed (v1.9.0, April 2026) at FotMob's request**, and FiveThirtyEight was removed as dead. **The Champions League is not a built-in league.** The defaults are the big 5 plus `INT-World Cup`, `INT-European Championship` and `INT-Women's World Cup`, so UCL must be added through a custom `league_dict.json` (unsupported by maintainers). Currently broken or limited: **ClubElo (API down, 502, reportedly moved behind auth)**, **FBref (Cloudflare/CAPTCHA, advanced stats gone)**, and WhoScored (various). Among peers, ScraperFC (4.5.0, April 2026) ships UCL configs for FBref and Sofascore, LanusStats is active (2.1.13, October 2026), and **worldfootballR is archived/unmaintained**.

### Cited Findings
**Version and release history (PyPI is authoritative for dates)**
- PyPI release dates: 2026.43.0 on 19 Oct 2026, 1.9.1 on 24 Jul 2026, 1.9.0 on 12 Apr 2026, 1.8.8 on 16 Jan 2026, 1.8.7 on 9 Feb 2025. — [PyPI soccerdata release history](https://pypi.org/project/soccerdata/#history)
- 2026.43.0: moved to automated weekly CalVer releases; escaped unsafe team names in FBref and ClubElo cache paths; fixed Understat assist player IDs; locale-independent English month parsing. — [GitHub releases](https://github.com/probberechts/soccerdata/releases)
- 1.9.1: WhoScored `event_id` column; SeleniumBase CAPTCHA solver for WhoScored, SoFIFA and FBref; ClubElo team-history URL fix. — [GitHub releases](https://github.com/probberechts/soccerdata/releases)
- 1.9.0: **removed FotMob scraping at FotMob's request**; removed FiveThirtyEight (dead); Selenium Cloudflare bypass for FBref and SoFIFA; Sofascore URL and TLS-fingerprint fixes; Understat moved to new JSON endpoints; replaced undetected_chromedriver with SeleniumBase; dropped Python 3.9, added 3.14. — [GitHub releases](https://github.com/probberechts/soccerdata/releases)
- Note: the GitHub releases page, as rendered by the fetch tool, gave years inconsistent with PyPI (for example it showed 1.9.0 as April 2025). PyPI dates are used here.

**Sources wrapped (current master)**
- `soccerdata.__all__` = `ESPN, ClubElo, FBref, MatchHistory, SoFIFA, Sofascore, Understat, WhoScored`. — [soccerdata __init__.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/__init__.py)
- PyPI description lists Club Elo, ESPN, FBref, Football-Data.co.uk, Sofascore, SoFIFA, Understat and WhoScored. — [PyPI soccerdata](https://pypi.org/project/soccerdata/)

**Champions League support**
- Built-in `LEAGUE_DICT` has only `ENG-Premier League`, `ESP-La Liga`, `ITA-Serie A`, `GER-Bundesliga`, `FRA-Ligue 1`, `INT-World Cup` (FBref, WhoScored), `INT-European Championship` (FBref, Sofascore, WhoScored) and `INT-Women's World Cup`. There is **no `INT-Champions League`**. — [soccerdata _config.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/_config.py)
- Extra leagues go in `SOCCERDATA_DIR/config/league_dict.json`, mapping a generic name to each source's internal id plus `season_start` / `season_end`. The docs warn that errors on self-added leagues are "not to be opened as issues". — [soccerdata howto: custom leagues](https://github.com/probberechts/soccerdata/blob/master/docs/howto/custom-leagues.rst)
- Known internal ids usable for a custom UCL entry: FBref competition name "Champions League" / comp 8 (from ScraperFC); Sofascore unique-tournament id `7`; ESPN slug `uefa.champions` (verified, see section 4). — [ScraperFC comps.yaml](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/comps.yaml)
- No open soccerdata issue mentions the Champions League. — [soccerdata open issues](https://github.com/probberechts/soccerdata/issues?q=is%3Aissue+is%3Aopen)

**Broken or limited per open issues (as of mid-December 2026; 26 open)**
- **#977 ClubElo** (23 Sep 2026): `api.clubelo.com` returns 502 Bad Gateway for every path, so `read_by_date()` and `read_team_history()` fail. The reporter believes the API "has moved behind authentication" and registration isn't open. The website still embeds vega-lite JSON (top 50 clubs, and per-club Elo history only from about September 2022). — [issue #977](https://github.com/probberechts/soccerdata/issues/977)
- **#967 FBref** CAPTCHA error (5 Aug 2026). — [open issues](https://github.com/probberechts/soccerdata/issues?q=is%3Aissue+is%3Aopen)
- **#880 FBref** team match stats no longer scraped for several big-5 leagues (24 Aug 2025). — [open issues](https://github.com/probberechts/soccerdata/issues?q=is%3Aissue+is%3Aopen)
- **#974 WhoScored** `read_season_stages` fails on non-English season pages (25 Aug 2026). Also older WhoScored issues #715 (wontfix), #440 and #93. — [open issues](https://github.com/probberechts/soccerdata/issues?q=is%3Aissue+is%3Aopen)
- **#702 SoFIFA** women's leagues not downloading. — [open issues](https://github.com/probberechts/soccerdata/issues?q=is%3Aissue+is%3Aopen)
- No open issue tracks the FBref advanced-stats removal specifically. — [open issues](https://github.com/probberechts/soccerdata/issues?q=is%3Aissue+is%3Aopen)

**Other wrappers**
- **ScraperFC**: latest 4.5.0, uploaded 8 April 2026. Modules: capology, clubelo, fbref (plus match helpers), sofascore, transfermarkt, understat. `comps.yaml` has a "UEFA Champions League" entry (FBref comp 8 history URL; Sofascore id 7). — [PyPI ScraperFC JSON](https://pypi.org/pypi/ScraperFC/json); [ScraperFC repo](https://github.com/oseymour/ScraperFC)
- **LanusStats**: latest 2.1.13, uploaded 3 October 2026. It describes itself as a Python library for scraping football data and visualising it. Its UCL coverage per source was not checked. — [PyPI lanusstats JSON](https://pypi.org/pypi/lanusstats/json)
- **worldfootballR (R)**: the GitHub repo is **archived** (last push 18 Sep 2025). The README begins "# Archived" and says the package "will no longer be maintained". — [JaseZiv/worldfootballR](https://github.com/JaseZiv/worldfootballR)

### Inferences
- For a portfolio project, soccerdata remains the most coherent Python wrapper, with a unified multi-source API and caching. But for UCL every source requires a hand-written custom league entry, and the maintainers will not support it. Expect to debug parsing differences, such as UCL's league phase versus knockouts and two-legged ties.
- The best-functioning UCL-capable soccerdata sources in late 2026 are probably **ESPN** (plain JSON API, no anti-bot seen) and **Sofascore** (TLS-fingerprint workaround in place). FBref, WhoScored and SoFIFA need SeleniumBase plus CAPTCHA handling, and ClubElo is currently down via API.
- worldfootballR's archiving plus the loss of FBref advanced data means older tutorials and blog pipelines built on FBref xG (2019 to 2025) are now largely non-reproducible. That is worth stating in a project README as context.

### Gaps
- Whether soccerdata's Sofascore and WhoScored readers actually work end-to-end for a custom UCL entry (league phase plus knockouts) was not tested; no scraping was done.
- The contents of soccerdata v1.8.8 (PyPI, 16 Jan 2026) were not visible in the fetched release list.
- ScraperFC and LanusStats open-issue state was not reviewed in depth.

## 4. ESPN and ClubElo for UCL 2024/25

### Takeaway
**ESPN works and is easy for UCL 2024/25.** First-hand checks show its public JSON API (league slug `uefa.champions`, season label `2024`) returns schedules and scores. The match summaries include full lineups (starter, sub-in/out, formation place, jersey, position), basic player stats, a team box score (possession, shots, passes, tackles and more), key events and commentary. It has **no xG**. **ClubElo** is the natural source for pre-match strength ratings for a match-outcome model or tournament simulator. Its CSV API (`api.clubelo.com`) was **unreachable on 2026-12-16** (consistent with soccerdata issue #977 saying it moved behind auth), while the website still loads.

### Cited Findings
- soccerdata's ESPN reader wraps `http://site.api.espn.com/apis/site/v2/sports/soccer`, with endpoints `/{league}/scoreboard?dates=YYYYMMDD` and `/{league}/summary?event={id}`, and methods `read_schedule` and `read_matchsheet`. — [soccerdata espn.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/espn.py)
- First-hand (2026-12-16): `site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard?dates=20250531` returned HTTP 200 with league "UEFA Champions League", season year 2024, and event `733620` "Internazionale at Paris Saint-Germain" with score 5–0 (the 2025 final). — direct request to [ESPN scoreboard API](https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard?dates=20250531)
- First-hand: `.../uefa.champions/summary?event=733620` returned keys including `boxscore`, `rosters`, `keyEvents` (24), `commentary`, `gameInfo`, `odds`, `standings`, `headToHead`-style `seasonseries` and `lastFiveGames`. Rosters had 22 players per team with fields `starter`, `subbedIn`, `subbedOut`, `formationPlace`, `position`, `jersey` and `athlete`. Player stats were appearances, fouls, cards, own goals, goalsConceded, saves, shotsFaced, goalAssists, shotsOnTarget, totalGoals and totalShots. Team box score included possessionPct, totalShots, shotsOnTarget, passes and accuracy, crosses, long balls, blockedShots, tackles, interceptions, clearances, corners, offsides and penalties. **No xG field.** — direct request to [ESPN summary API](https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/summary?event=733620)
- ClubElo's soccerdata reader uses the CSV API `http://api.clubelo.com` (`read_by_date`, `read_team_history`). — [soccerdata clubelo.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/clubelo.py)
- First-hand (2026-12-16): `http://api.clubelo.com/2025-05-31` failed to connect (curl status 000, timeout or no response), while `https://clubelo.com/` returned 200. — direct requests
- Issue #977 (23 Sep 2026): the API returns 502 and has reportedly moved behind authentication with no open registration. The website embeds per-club Elo series only from about September 2022. That still **covers the whole 2024/25 season**, but needs page-scraping of embedded vega-lite JSON. — [soccerdata issue #977](https://github.com/probberechts/soccerdata/issues/977)
- ScraperFC also has a `clubelo.py` module (likely the same API, so probably affected the same way; not tested). — [ScraperFC repo](https://github.com/oseymour/ScraperFC)

### Inferences
- ESPN is a good backbone for UCL 2024/25 fixtures, results, lineups and basic team and player match stats. It also offers stable numeric event IDs. It is not documented or officially public, so it could change without notice; cache raw JSON responses locally.
- ClubElo covers clubs across UEFA associations (prior knowledge, **unverified this session**), so it is well suited to a pre-match Elo feature for all 36 UCL 2024/25 league-phase clubs and to Monte Carlo tournament simulation. Given the API outage, plan a fallback: compute your own Elo from results (for example from ESPN or football-data across domestic leagues plus UEFA), or parse the clubelo.com embedded JSON for 2024/25.
- Elo snapshots from before the outage, from any existing cached CSVs or Kaggle mirrors, would also work, but check their licence and provenance first.

### Gaps
- Whether ClubElo has opened API registration or keys since September 2026; nothing found.
- ESPN's terms of use for its site API were not reviewed. Its documentation status (unofficial) is from general knowledge.
- Whether ESPN's `uefa.champions` 2024/25 data includes the qualifying rounds was not checked; only the final was sampled.

## 5. Team and player ID schemes and cross-source matching

### Takeaway
Each source has its own ID namespace and none share IDs. FBref uses 8-character hex IDs for squads, players and matches. ESPN uses numeric event, team and athlete IDs. Sofascore uses numeric ids (UCL unique-tournament id 7). ClubElo keys teams by name strings. Understat uses numeric ids. Cross-source matching needs a hand-maintained crosswalk table, which is a natural, portfolio-worthy data-engineering artefact. soccerdata only helps partially, through team-name replacement files.

### Cited Findings
- FBref squad URLs embed an 8-hex-character ID, for example `/en/squads/e2bede9e/...`. — [fbref.com squad page](https://fbref.com/en/squads/e2bede9e/Dusseldorf-U19-Stats). Player (`/en/players/{8hex}/`) and match (`/en/matches/{8hex}/`) URLs follow the same pattern; this is prior knowledge and is **not re-verified this session** because of the Cloudflare block.
- soccerdata has an open enhancement request **#728 "FBref: unique IDs for players and teams"** (16 Oct 2024). That suggests its FBref outputs do not consistently expose those hex IDs as columns. — [soccerdata open issues](https://github.com/probberechts/soccerdata/issues?q=is%3Aissue+is%3Aopen)
- soccerdata v1.8.5 unified team-name replacement loading across ClubElo, FotMob, SoFIFA and FBref. This is a name-based normalisation mechanism, not an ID crosswalk. — [soccerdata releases](https://github.com/probberechts/soccerdata/releases)
- ClubElo's API is name-keyed (for example `/Liverpool`, `/Bayern`). — [soccerdata issue #977](https://github.com/probberechts/soccerdata/issues/977)
- ESPN uses numeric ids (for example event `733620`), with `athlete` objects per roster entry. — direct request to [ESPN summary API](https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/summary?event=733620)
- Sofascore's UCL unique-tournament id is `7`. — [ScraperFC comps.yaml](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/comps.yaml)

### Inferences
- For UCL 2024/25, with 36 league-phase clubs and about 189 matches, a manual team crosswalk is tiny and should be checked into the repo (for example `team_id_map.csv` with columns fbref_id, espn_id, sofascore_id, clubelo_name, understat_id). Matches can be joined on (date, home team, away team) after team mapping. Players are harder: match on (team, shirt number, normalised name, birthdate) and keep a manual-override file.
- FBref's hex IDs are stable and widely referenced in community datasets, so they remain a good canonical key even if FBref's advanced stats are gone. The catch is that collecting them now requires passing Cloudflare.

### Gaps
- Whether any maintained open crosswalk (FBref ↔ Transfermarkt ↔ Sofascore ↔ ESPN) exists in 2026 was not researched in this pass.
- Understat team and player ID format was not checked first-hand (Understat returned a bot shell).
