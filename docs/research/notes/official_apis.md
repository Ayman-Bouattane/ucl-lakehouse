# Official / commercial football data APIs for UCL 2024/25 (as of Dec 2026)

Scope note: Research was done from public docs, pricing pages, third-party blogs and GitHub posts only. No accounts or API keys were used. api-football.com and api-sports.io returned HTTP 403 to automated fetches, so API-Football facts come from search snippets and GitHub reports, not official pages read in full. Season key convention: football-data.org, API-Football and most vendors use the start year "2024" for 2024/25. UEFA's own front-end APIs use the end year (seasonYear=2025).

## football-data.org: free tier, CL, season 2024, fields, rate limits

### Takeaway
The Champions League is one of the 12 "free forever" competitions. But the free plan gives only fixtures, delayed scores, schedules and tables. Lineups, subs, goal scorers, bookings and squads need "Free + Deep Data" (EUR 29/month), and team match stats are a separate EUR 15 add-on. Whether a free key can read past season 2024 is not confirmed by any official page; third-party sources conflict.

### Cited Findings
- Free tier competitions: Champions League, Primeira Liga, Premier League, Eredivisie, Bundesliga, Ligue 1, Serie A, La Liga, Championship, Brasileirao Serie A, World Cup, European Championship. The site says "Access to data of these leagues & cups is free. Forever." — [football-data.org coverage](https://www.football-data.org/coverage)
- Plans (per month): Free EUR 0, 12 competitions, 10 calls/min, "Scores delayed, fixtures, schedules delayed, league tables". Free w/ Livescores EUR 12, 20 calls/min. ML Pack Light EUR 29, 20 calls/min, adds "advanced trend/form data, 10 seasons of history". Free + Deep Data EUR 29, 30 calls/min, adds "line-ups & subs, goal scorers, bookings/cards, squads". Standard EUR 49 (30 comps, 60/min), Advanced EUR 99 (50 comps, 100/min), Pro EUR 199 (100 comps, 120/min). — [football-data.org pricing](https://www.football-data.org/pricing)
- Statistic Add-On (EUR 15, requires a base plan): corners, free kicks, goal kicks, offsides, fouls, possession, saves, throw-ins, shots on/off goal, cards. Odds Add-On EUR 15. — [football-data.org pricing](https://www.football-data.org/pricing)
- History depth is stated only for ML Pack Light (10 seasons). The pricing page does not say how much history other plans get. — [football-data.org pricing](https://www.football-data.org/pricing)
- Rate limits in the official policies: unauthenticated 100 requests per 24 hours (area and competition lists only); registered free 10 requests/min; Standard 30/min; higher plans 60/min. These numbers differ slightly from the pricing page's per-plan figures. — [football-data.org v4 policies](https://docs.football-data.org/general/v4/policies.html)
- Match detail is controlled by headers X-Unfold-Lineups, X-Unfold-Bookings, X-Unfold-Subs and X-Unfold-Goals. — [football-data.org v4 policies](https://docs.football-data.org/general/v4/policies.html)
- The policies page defines "current season" as "the season of a competition with the latest starting date" and says nothing explicit about free access to past seasons. — [football-data.org v4 policies](https://docs.football-data.org/general/v4/policies.html)
- Third-party claim (competitor blog, May 2026): free tier access is "limited to the current season"; lineups, substitutions and cards need paid access. — [TheStatsAPI blog](https://www.thestatsapi.com/blog/football-data-org-free-tier-limits-2026). A December 2026 comparison reportedly says the free tier "covers the current and the previous season", but the context is ambiguous. — [Football Charts free data comparison](https://www.football-charts.com/free-football-data) (seen in search snippet only, not fetched)
- One GitHub issue reports that football-data.org returns 403, not 404, for resources outside a plan. — [search result: Football-Tracking-App / tauri-convex-chat-app issues, via search snippet](https://github.com/NoahGiesel/tauri-convex-chat-app/issues/100)
- Search snippets say football-data.org's terms require attribution and restrict use of data after a subscription ends. The terms page (api.football-data.org/register) returned 404 when fetched, so this is unverified. — [search result listing](https://api.football-data.org/register)

### Inferences
- For UCL 2024/25 in late 2026, the current UCL season is 2026/27. So 2024/25 is two seasons back. If the free tier really covers only the current season (or current plus previous), season=2024 is probably blocked on free. Treat it as likely paid (ML Pack Light or Deep Data) until a real request shows otherwise.
- Even if a free key can read 2024 fixtures, it gives only scores and fixtures. Lineups, scorers and cards need Deep Data (EUR 29/month, one month is enough for a one-week project). No event coordinates, xG or player match stats at any tier.
- football-data.org's UCL competition id is commonly 2001 with code "CL". That comes from prior knowledge and was not re-checked this session.

### Gaps
- No official statement found on whether the free tier allows `season=2024` for CL. A single test call (`/v4/competitions/CL/matches?season=2024`) would settle it, but that needs a key, which is out of scope.
- Full terms text on storing and redistributing data in a public repo was not retrieved (404).
- Whether ML Pack Light's "10 seasons of history" includes Deep Data fields (lineups) is not stated.

## API-Football (api-sports.io / RapidAPI): free plan, past seasons, UCL id, coverage, xG

### Takeaway
The free plan is 100 requests/day and covers all endpoints. Many 2025-2026 GitHub reports quote the error "Free plans do not have access to this season, try from 2022 to 2024", which suggests season 2024 (UCL 2024/25) is reachable on free. That is the best case for a free, complete event-level match source, but it is unverified on an official page. API-Football has no shot coordinates. An expected_goals field exists in team fixture statistics for some leagues, but UCL 2024 coverage of it is not confirmed.

### Cited Findings
- Official pricing (via search snippet): free plan gives "access to the entire API, simply by registering on our dashboard", with "100 Requests / day". — [api-football.com pricing (snippet; page 403 on fetch)](https://www.api-football.com/pricing)
- A beginner's guide on the vendor site says the free plan covers "recent seasons" and the daily quota is 100 requests per 24 hours. — [API-Football beginner's guide (snippet; page 403)](https://www.api-football.com/news/post/how-to-get-started-with-api-football-the-complete-beginners-guide)
- Several GitHub projects report the free-plan error "Free plans do not have access to this season, try from 2022 to 2024", including for fixtures, lineups and team syncs. — [gabcastrobat/Repo2 PR #3](https://github.com/gabcastrobat/Repo2/pull/3); [gunnarwrld/futbol_data_aggregator_api PR #20](https://github.com/gunnarwrld/futbol_data_aggregator_api/pull/20) (pins season to 2024 as the workaround); [Mahiruni/Ethiolivesoccer PR #4](https://github.com/Mahiruni/Ethiolivesoccer/pull/4)
- One thread says it is disputed whether a free key can read the current season, with reports on both sides. — [felipezanucci/tumtum PR #78](https://github.com/felipezanucci/tumtum/pull/78)
- Other projects moved off API-Football because the free plan did not cover the current season (switching to ESPN's public API or Highlightly). — [youssef20031/ACL_M3 PR #60](https://github.com/youssef20031/ACL_M3/pull/60); [rayS2543/sports-analyzer PR #12](https://github.com/rayS2543/sports-analyzer/pull/12)
- API-Football terms (snippet): data comes from partners and it is "prohibited to resell this data to third parties"; "the resale of our data without permission is not permitted". — [api-football.com terms (snippet)](https://www.api-football.com/terms)
- A Sportmonks marketing page says many API-Football leagues return fixtures but no match or player statistics. This is a competitor's claim and does not name the UCL. — [Sportmonks: API-Football alternative](https://www.sportmonks.com/football-api/alternatives/api-football/)

### Inferences
- If the "2022 to 2024" window is right, UCL 2024/25 (league=2, season=2024) is in the free window. At 100 requests/day a full pull is tight but doable over a few days: 189 UCL 2024/25 matches (league phase 144 plus knockout play-offs and rounds; the count is from prior knowledge) x up to 4 calls each (fixture detail, events, lineups, players/statistics). One `/fixtures?id=` call can return events, lineups, statistics and players together for a single fixture, and `/fixtures?ids=` accepts up to 20 ids. That would cut it to about 10 calls. These endpoint details are from prior knowledge of the v3 docs and were not re-checked (the docs return 403).
- UCL league id 2 in API-Football and the coverage flags (`fixtures.events`, `fixtures.lineups`, `fixtures.statistics_fixtures`, `fixtures.statistics_players`) come from prior knowledge of the v3 `/leagues` response. For a top competition like the UCL they are very likely all true for 2024, but this was not verified.
- The "2022 to 2024" window probably moves each year. By late 2026 it may have shifted (for example to 2023-2025), which could still include 2024. Verify with one `/leagues?id=2` call.
- Shot coordinates: none in API-Football (no x/y on events). xG: an `expected_goals` team statistic appears in fixture statistics for some competitions in recent seasons (prior knowledge, unverified for UCL 2024).
- Storing raw API responses in a public repo is probably a breach of "no resale/redistribution" spirit. Safer: commit code plus derived aggregates, and gitignore raw JSON.

### Gaps
- Could not read official API-Football docs or pricing directly (HTTP 403 on api-football.com and api-sports.io). The free-plan season window, the UCL league id, the coverage flags and expected_goals availability are unconfirmed from official sources.
- RapidAPI pricing page rendered empty ("API Hub") and could not be checked.
- Full terms text on non-commercial public sharing not retrieved.

## SportMonks: free plan, Champions League cost, xG add-on

### Takeaway
The free plan covers only the Danish Superliga and Scottish Premiership, so it has no UCL. The cheapest UCL route is Starter (EUR 29/month, pick any 5 leagues) with a 14-day free trial. xG is an add-on (xG and Pressure Index bundle from about EUR 24-29/month), and Sportmonks lists the Champions League (id 2) among xG-covered competitions, with data from 2024/25 at best.

### Cited Findings
- Free plan leagues: Danish Superliga (id 271) and Scottish Premiership (id 501), plus their play-offs per plan pages; rate limit quoted as 180 calls per hour per endpoint or entity (pages disagree on the unit). — [Sportmonks get started docs (snippet)](https://docs.sportmonks.com/football-api-documentation/get-started/get-started); [Sportmonks soccer API page (snippet)](https://sportmonks.com/soccer-api)
- Paid plans (EUR/month, monthly / yearly billing): Starter 29 / 24, "Pick any 5 leagues worldwide", 2,000 calls per entity per hour; Growth 99 / 79, 30 leagues, 2,500/hour; Pro 249 / 199, 120 leagues, 3,000/hour; Enterprise custom, all 2,300+ leagues, 5,000/hour. — [Sportmonks plans and pricing](https://www.sportmonks.com/football-api/plans-pricing)
- Data older than three seasons is a one-time add-on from EUR 29 on Starter, Growth and Pro. Paid plans have a 14-day free trial (card charged after 14 days unless cancelled; one trial only). — [Sportmonks plans and pricing](https://www.sportmonks.com/football-api/plans-pricing)
- "xG and Pressure Index" bundle from EUR 24/month (shown as EUR 29 with "Save 15%"). No separate xG-only price shown. — [Sportmonks plans and pricing](https://www.sportmonks.com/football-api/plans-pricing)
- xG coverage list includes "Champions League, Europe, ID 2". xG Basic (post-match) or xG Advanced (live plus post-match) add-ons, "Available with all base plans (Starter, Growth, Pro, Enterprise)". The page warns "inclusion here does not guarantee data back to the 2024/2025 season for every competition". — [Sportmonks xG coverage](https://docs.sportmonks.com/v3/tutorials-and-guides/tutorials/expected/coverage)
- Sportmonks' xG data is described as available "from the 2024/2025 season to date". — [Sportmonks expected coverage (search snippet)](https://docs.sportmonks.com/football/tutorials-and-guides/tutorials/expected/coverage)

### Inferences
- UCL 2024/25 is within the "three seasons" window as of late 2026 (2024/25, 2025/26, 2026/27), so no history add-on should be needed. Borderline: re-check if the window counts differently.
- A one-week project could use the 14-day Starter trial (UCL as one of 5 leagues) plus the xG add-on, for EUR 0 if cancelled in time. That needs a card and is not truly free.
- Sportmonks' Champions League league id is 2, which matches API-Football's UCL id of 2 by coincidence. They are separate ID spaces.

### Gaps
- Whether xG add-ons are included in the trial was not found.
- Whether 2024/25 UCL xG is actually populated (versus listed) is not confirmed.
- Sportmonks terms of service on public redistribution not read (the page exists at [sportmonks.com/terms-of-service](https://www.sportmonks.com/terms-of-service/)).

## UEFA's own data (uefa.com front-end APIs) and terms

### Takeaway
uefa.com is powered by undocumented, keyless JSON hosts (match.uefa.com, comp.uefa.com, standings.uefa.com, matchstats.uefa.com), and community wrappers expose matches, lineups, events and team match statistics. It is free and authoritative, but unofficial, can change without notice, and UEFA's terms limit use to private non-commercial purposes and ban scraping. No source confirmed that UEFA's xG or shot coordinates are exposed.

### Cited Findings
- Documented hosts: comp.uefa.com `/v2/competitions`, `/v2/players`, `/v2/teams`; match.uefa.com `/v5/matches` (competitionId, seasonYear, limit, offset) and `/v5/livescore`; standings.uefa.com `/v1/standings`; matchstats.uefa.com `/v1/team-statistics/{match_id}`. — [SportsDataverse UEFA reference](https://py.sportsdataverse.org/docs/soccer/reference/uefa)
- `competitionId` 1 = Champions League (3 = Europa League, 2019 = Conference League); `seasonYear` is the season's end year, so 2025 = 2024/25. Described as "keyless front-end hosts"; error notes list 401/403/429. — [SportsDataverse UEFA reference](https://py.sportsdataverse.org/docs/soccer/reference/uefa)
- Returned data: match status, teams, scores, kick-off, matchday, stadium, referees, player of the match; team statistics stored as a JSON list per team. Event timelines, player match stats, xG and shot coordinates are not documented there. — [SportsDataverse UEFA reference](https://py.sportsdataverse.org/docs/soccer/reference/uefa)
- The MIT-licensed TypeScript wrapper `uefa-api` provides `getMatches`, `getMatch`, `getLineups`, `getMatchEvents` (goals, cards, substitutions), `getMatchStats` (per-team), `getLivescore`, `getCompetitions`, `getStandings`, `getTeams`, `getPlayers`. It has no player match stats method and no disclaimer. — [ErikMichelson/uefa-api](https://github.com/ErikMichelson/uefa-api)
- Other projects describe it as UEFA's "undocumented JSON API that powers uefa.com and the UCL app", with specs reverse-engineered from captures that can change without notice. One pipeline also uses compstats.uefa.com/v2/team-ranking and has an x-api-key in its README (unofficial key, not reproduced here). — [search results incl. sdv-swagger PR #19](https://github.com/saiemgilani/sdv-swagger/pull/19), [pintoflow17/uefa-api README](https://github.com/pintoflow17/uefa-api/blob/main/README.md)
- UEFA terms of use (search snippet): users get "a limited, revocable, non-exclusive license to access and use the UEFA Platforms privately for non-commercial purposes"; sharing Content beyond what the terms allow is barred, and the terms ban scraping and using Content to train AI tools. — [uefa.com terms and conditions (snippet)](https://uefa.com/termsconditions/)

### Inferences
- For a portfolio repo, UEFA endpoints give the most authoritative UCL 2024/25 match, lineup and event data for free. The legal risk is real: the terms ban scraping. Practical mitigation: do not commit raw responses, rate-limit politely, cite uefa.com, and keep it non-commercial. This is not legal advice.
- UEFA does publish xG on uefa.com match centres in recent seasons (prior knowledge). Whether it appears in matchstats.uefa.com team-statistics JSON was not verified. Player-level stats likely come from separate endpoints (for example compstats or masapi), which were not documented in the sources found.

### Gaps
- No official UEFA API documentation exists. Endpoint stability, key requirements and xG/shot fields for 2024/25 were not verified (no live calls made).
- The full UEFA terms page text was not retrieved (uefa.com/termsofuse returned 404; only snippets of /termsconditions seen).

## Other APIs worth considering, terms, and cross-source ID matching

### Takeaway
No other free API checked this session covers UCL 2024/25 events with coordinates. Terms across vendors converge on: no resale or bulk republication of raw data. Each source uses its own ID scheme, so cross-source matching has to be done on date plus normalized team names.

### Cited Findings
- Comparison: TheStatsAPI prohibits redistributing or republishing data "in bulk, in whole or in substantial part, as a standalone dataset, feed, or database". FootyStats' FAQ says that once retrieved, data can be used for your own analysis with no attribution required. — [TheStatsAPI terms](https://www.thestatsapi.com/terms); [FootyStats API FAQ](https://footystats.org/api/documentations/faq)
- Developers switching off API-Football and football-data.org commonly use ESPN's free public API (scoreboards, lineups, goal minutes) or Highlightly's free tier. These are unofficial or third-party; terms not verified. — [rayS2543/sports-analyzer PR #12](https://github.com/rayS2543/sports-analyzer/pull/12); [onimisib93-Bello/onibsport PR #16](https://github.com/onimisib93-Bello/onibsport/pull/16)
- ID schemes found: UEFA competitionId=1, seasonYear=2025 for 2024/25 ([SportsDataverse](https://py.sportsdataverse.org/docs/soccer/reference/uefa)); Sportmonks Champions League id 2 ([Sportmonks xG coverage](https://docs.sportmonks.com/v3/tutorials-and-guides/tutorials/expected/coverage)); API-Football UCL league=2, season=2024 and football-data.org CL / 2001, season=2024 (prior knowledge, unverified this session).

### Inferences
- Recommended stack for a free, one-week build (to be verified): API-Football free plan for fixtures, lineups, events and team/player match stats for league=2, season=2024; football-data.org free for a fixtures/results cross-check if season 2024 is allowed; StatsBomb open data or Understat-type sources for xG and shot coordinates if covered by other researchers (UCL 2024/25 shot-level data is not available from any free official API found here).
- Cross-source join key: (kick-off date in UTC, normalized home team, normalized away team), with a hand-curated team alias table (about 36 league-phase clubs plus qualifiers). Players need name plus date of birth or team matching.
- Repo hygiene for terms: commit code, schemas and derived or aggregated tables; keep raw API dumps out of git (or small samples only); add an attribution section in the README naming each source.

### Gaps
- TheSportsDB, OpenLigaDB, StatsBomb (paid API), Opta / Stats Perform and Wyscout were not researched within this session's tool budget. No claims are made about their UCL 2024/25 coverage or prices.
- No 2025-2026 GitHub project was found that pulled UCL 2024/25 specifically from these APIs end to end.
