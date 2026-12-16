# ESPN plus StatsBomb anchor a defensible UCL build

For a one-week public-GitHub build on UCL 2024/25, use **ESPN's keyless site API as the match-level backbone**, with **openfootball's public-domain fixtures** committed as the legally clean reference. Train xG on **StatsBomb Open Data**, about 88,000 shots under a non-commercial, attribution-required agreement. Treat **Sofascore's shot map** as the only practical per-shot UCL 2024/25 source: it has x/y, body part, situation and provider xG, but run it as a local-only, gitignored extract, and only after a day-1 spike shows it can be reached without defeating a bot challenge. The rest of the landscape fell apart during 2026, which is why this matters. **FBref deleted all Opta-sourced advanced stats, xG included, on 20 January 2026**. **FotMob's terms now forbid scraping, and FotMob forced soccerdata to remove its scraper**. **ClubElo's API has been returning 502 since September 2026**. **No openly licensed shot- or event-level dataset for UCL 2024/25 exists**: StatsBomb's UCL coverage stops at 2018/19 and consists mostly of finals. Of the data-science pieces, the Dixon-Coles/Monte Carlo tournament simulator is best supported because it needs only results plus strength ratings. The xG model is the strongest portfolio story, since training is fully legal and UCL scoring depends on one spike. Player similarity and roles is the weakest fit for the recommended data. Every recommendation below should be confirmed by a short list of day-1 spikes before the medallion design is frozen.

## The match layer is solved: ESPN verified, openfootball clean, UEFA authoritative but off-limits

ESPN is the only match source confirmed first-hand in this survey to serve UCL 2024/25 without a key, a browser or a paywall. A request to the `uefa.champions` scoreboard for 31 May 2025 returned HTTP 200 with season year 2024 and **event `733620`, "Internazionale at Paris Saint-Germain", 5–0** ([ESPN scoreboard API](https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard?dates=20250531), checked 2026-12-16). The matching summary endpoint returned the following ([ESPN summary API](https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/summary?event=733620)):

| Block | Contents |
|---|---|
| Rosters | 22 players per side, each with starter, sub-in/out, formation place, position and jersey |
| Player stats | Shots, shots on target, goals, assists, saves, fouls and cards |
| Team box score | Possession, shots, passes and accuracy, crosses, tackles, interceptions, clearances, corners and offsides |
| Other | 24 key events, plus commentary |
| xG | **None** |

soccerdata already wraps these two endpoints (`read_schedule`, `read_matchsheet`) ([soccerdata espn.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/espn.py)). The API is undocumented and unofficial, and its terms were not reviewed. So cache raw JSON locally and do not commit it.

The season has **189 matches and 618 goals** per UEFA ([UEFA statistics](https://www.uefa.com/uefachampionsleague/history/seasons/2025/statistics)): 144 league-phase matches, 16 knockout play-off legs and 29 matches from the Round of 16 through the final. That total is the completeness check for the bronze layer. One research note's estimate of "about 191" double-counts the final.

openfootball's `champions-league` repo has a 2024-25 folder of **public-domain fixtures and results**. It has no lineups or stats, but it is the only UCL 2024/25 asset that can be committed to a public repo without any licence question ([openfootball/champions-league](https://github.com/openfootball/champions-league)). Use it as a dbt seed and as a reconciliation target for ESPN.

UEFA's own front-end hosts are the most authoritative free option. They include match.uefa.com `/v5/matches` with `competitionId=1` and `seasonYear=2025` (the end year), standings.uefa.com and matchstats.uefa.com team statistics, all keyless ([SportsDataverse UEFA reference](https://py.sportsdataverse.org/docs/soccer/reference/uefa)). The MIT-licensed `uefa-api` wrapper adds lineups and goal/card/substitution events ([ErikMichelson/uefa-api](https://github.com/ErikMichelson/uefa-api)). But UEFA's terms grant only private, non-commercial use and **ban scraping and AI training** ([uefa.com terms, search snippet](https://uefa.com/termsconditions/)). For a public repo, UEFA is at most an optional local cross-check. Whether its JSON exposes xG or shot coordinates is unverified.

The commercial APIs mostly fail the "free and complete" test:

- **football-data.org** lists the Champions League among its 12 free competitions. Free keys get fixtures, delayed scores and tables only. Lineups, scorers and cards require "Free + Deep Data" at EUR 29/month, and team stats are a further EUR 15 add-on ([football-data.org pricing](https://www.football-data.org/pricing)). No official page says whether a free key can read `season=2024`. A competitor blog says the free tier covers the current season only ([TheStatsAPI](https://www.thestatsapi.com/blog/football-data-org-free-tier-limits-2026)), so assume it is blocked until tested.
- **API-Football** gives 100 requests/day on its free plan ([api-football.com pricing, snippet](https://www.api-football.com/pricing)). Many 2025–26 GitHub projects quote the free-plan error "try from 2022 to 2024", which implies season 2024 is reachable ([gunnarwrld PR #20](https://github.com/gunnarwrld/futbol_data_aggregator_api/pull/20)). That makes it a credible fallback for lineups and player match stats. Three things are unverified: the UCL id `league=2`, the coverage flags, and any `expected_goals` field. API-Football has no shot coordinates at all, and its terms forbid reselling data ([api-football.com terms, snippet](https://www.api-football.com/terms)).
- **SportMonks**' free plan covers only Denmark and Scotland. The UCL needs Starter at EUR 29/month, which has a 14-day trial, plus an xG add-on from about EUR 24/month ([Sportmonks pricing](https://www.sportmonks.com/football-api/plans-pricing)). Its xG coverage page lists Champions League id 2 but warns that listing "does not guarantee data back to the 2024/2025 season" ([Sportmonks xG coverage](https://docs.sportmonks.com/v3/tutorials-and-guides/tutorials/expected/coverage)). It needs a card and is not truly free.

## Shot-level UCL 2024/25 survives only behind anti-bot walls

Every free route to per-shot UCL 2024/25 data runs through a site that blocks automated access and has not licensed its data.

**Sofascore** is the most workable of them. Its `/api/v1/event/{id}/shotmap` endpoint returns a nested `playerCoordinates` per shot. ScraperFC and LanusStats both consume it ([LanusStats sofascore.py](https://github.com/federicorabanos/LanusStats/blob/main/LanusStats/sofascore.py); [ScraperFC sofascore.py](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/sofascore.py)). The UCL is unique-tournament id 7 ([ScraperFC comps.yaml](https://github.com/oseymour/ScraperFC/blob/main/src/ScraperFC/comps.yaml)). The per-shot field list is **unverified** and must be confirmed on a live payload: `xg`, `xgot`, `bodyPart`, a `situation` enum (regular, assisted, fast-break, corner, set-piece, free-kick, penalty) and 0–100 coordinates with x measured from the attacked goal. Access has worsened steadily:

| Date | Change |
|---|---|
| May 2025 | TLS fingerprinting arrives ([soccerdata PR #835](https://github.com/probberechts/soccerdata/pull/835)) |
| June 2026 | The API starts returning `403 'challenge'` ([ScraperFC #93](https://github.com/oseymour/ScraperFC/issues/93)) |
| 16 Dec 2026 | Even robots.txt returns 403 to a plain client (direct check this session) |

LanusStats responded with a persistent `curl_cffi` session (merged 3 October 2026), and ScraperFC now routes calls through a headless browser. Sofascore's terms text could not be retrieved, and its site footer reads "All rights reserved" ([sofascore.com/terms-and-conditions](https://www.sofascore.com/terms-and-conditions)).

**WhoScored** carries the richest data: the full Opta event stream. Each event has x/y, end x/y, goal-mouth y/z, blocked x/y, Opta qualifiers (body part, play type, assisted, big chance) and an `event_id` that links a shot to its assist ([soccerdata whoscored.py](https://github.com/probberechts/soccerdata/blob/master/soccerdata/whoscored.py)). That makes it the only route to full events, and with them SPADL, xT and VAEP. It is also the hardest to justify. It needs Selenium, and soccerdata added a SeleniumBase **CAPTCHA solver** in July 2026 ([soccerdata PR #955](https://github.com/probberechts/soccerdata/pull/955)). An open bug (#974) breaks stage parsing for multi-stage competitions like the UCL ([soccerdata #974](https://github.com/probberechts/soccerdata/issues/974)). Its terms page returned a Cloudflare block, and the data is Opta's commercial product. Two further points are **unverified**: that WhoScored ships no xG, and that it is owned by Stats Perform.

**FotMob** has the cleanest shot map (league id 42, per-shot xG and xGOT) ([RShiri/XUCL](https://github.com/RShiri/XUCL)). It is the one source to exclude outright. Its terms, updated 22 October 2026, prohibit "scraping, reproduction, redistribution" without written consent ([fotmob.com/tos.txt](https://www.fotmob.com/tos.txt)). Its robots.txt disallows `/api/*` ([robots.txt](https://www.fotmob.com/robots.txt)). And FotMob opened an issue that got soccerdata's scraper removed in February 2026 ([soccerdata #918](https://github.com/probberechts/soccerdata/issues/918)). A public repo naming FotMob invites the same request.

The former free xG sources are gone for this season. **FBref removed xG, passing, GCA, defensive, possession and advanced keeper tables site-wide and retroactively on 20 January 2026**, after its data provider ended access ([withqwerty football-docs](https://github.com/withqwerty/football-docs/blob/main/docs/free-sources/fbref.md); [Heredia, 22 Jan 2026](https://ricardoheredia.substack.com/p/farewell-fbref-advanced-stats-when)). What remains is basic data (goals, shots, shots on target, cards, minutes, lineups) under UCL comp id 8. It sits behind a Cloudflare interactive challenge, which every request in this survey hit, and a 10-requests-per-minute jail ([SR bot policy](https://aws.sports-reference.com/bot-traffic.html)). Whether the 2024/25 UCL pages still show xG was not checked directly, but nothing reports a restoration. **Understat covers only six domestic leagues** and has no UCL ([soccerdata Understat docs](https://soccerdata.readthedocs.io/en/latest/datasources/Understat.html)).

**Kaggle and GitHub dumps** do not fill the gap. A targeted search found player aggregate tables, including a UEFA-scraped 2025 player CSV with an unverified licence ([Kaggle](https://www.kaggle.com/datasets/pabloramoswilkins/ucl-2025-players-data)), and a Barcelona-only FBref scrape. It found no UCL 2024/25 shot dataset.

## Comparison of all candidates, December 2026

| Source | UCL 2024/25 coverage | Key fields | Access and limits | Licence / ToS for a public repo | Reliability, Dec 2026 | IDs |
|---|---|---|---|---|---|---|
| **ESPN site API** | All matches (final verified first-hand) | Fixtures, scores, full lineups, basic player stats, team box score, key events; no xG | Keyless JSON; no anti-bot seen | Unofficial; terms not reviewed; keep raw local | **Working** (checked 2026-12-16) | Numeric event/team/athlete (final = 733620); slug `uefa.champions`, season 2024 |
| **openfootball** | Results and fixtures | Scores, dates, rounds | GitHub files | **Public domain**; commit freely | Stable | Names only |
| **UEFA.com endpoints** | Authoritative matches, lineups, events, team stats | xG/shots unverified | Keyless, undocumented | ToS bans scraping and AI training; local cross-check only | Works per wrappers; not live-tested | competitionId 1, seasonYear 2025 |
| **football-data.org** | CL is a free competition; season 2024 on free tier unclear | Free: fixtures and scores; Deep Data (EUR 29): lineups, scorers, cards | 10 calls/min free | Attribution; restrictions unverified | Stable service | CL / 2001, season 2024 (unverified) |
| **API-Football** | Season 2024 likely in free window (unverified) | Fixtures, events, lineups, team and player stats; no x/y | 100 req/day free | No resale; keep raw local | Stable; season window shifts | league 2, season 2024 (unverified) |
| **SportMonks** | UCL on paid plans; xG listed but not guaranteed for 24/25 | Fixtures, stats, xG add-on | EUR 29 Starter (14-day trial) + about EUR 24 xG | Terms not read | Stable, paid | league 2 (separate namespace) |
| **Sofascore** | Expected full (not audited) | Shot map x/y, xG, xGOT, body part, situation (unverified); lineups; heatmaps | Unofficial API; TLS fingerprinting, 403 challenge since June 2026 | ToS unretrieved; "All rights reserved"; local-only | **Fragile**: needs curl_cffi or browser | unique-tournament 7; integer event/team/player |
| **WhoScored (Opta)** | Expected full (not audited) | Full Opta events with x/y, qualifiers, assist links; no xG (unverified) | Selenium, Cloudflare, CAPTCHA | Opta commercial data; ToS blocked; never commit | **Fragile**: open stage bug #974 | Region/Tournament/Season/Stage; integer match/team/player |
| **FotMob** | Expected full | Shot map with xG and xGOT | Cloudflare, signed headers | **Explicitly prohibited**; enforced against soccerdata | Removed from soccerdata | league 42; matchId, teamId, playerId |
| **FBref** | Basic stats and lineups only | Goals, shots, SoT, cards, minutes; **xG removed 20 Jan 2026** | Cloudflare challenge; 10 req/min | Restrictive; text unretrieved | **Degraded** (CAPTCHA issue #967 open) | comp 8; 8-hex squad/player/match |
| **Understat** | **None** (domestic only) | Domestic xG for 5 of the 6 leagues it covers | Bot shell to plain clients | Unstated | Working via soccerdata JSON | Numeric |
| **ClubElo** | Ratings cover the season (site series from about Sep 2022) | Daily Elo | **API 502 since Sep 2026**; website JSON only | Unstated | **API down** | Name strings |
| **Kaggle / GitHub dumps** | Player aggregates; no shots | Minutes, assists etc. | Download | Licences unverified | n/a | Varies |
| **StatsBomb Open Data** | **No 24/25**; UCL 2003/04–2018/19, mostly finals (594 shots) | 88k shots, rich attributes, freeze frames, provider xG | GitHub / statsbombpy | Non-commercial, attribution plus logo | Active (last drop May 2026) | Integer match/team/player |
| **Wyscout public (2019)** | None (2017/18 leagues, WC18, Euro16) | 3.25M events, 0–100 coordinates, shot tags | Figshare | **CC BY 4.0** | Frozen since 2020 | Integer Wyscout ids |
| **soccerdata** | UCL only via custom `league_dict` (unsupported) | Wraps ESPN, Sofascore, WhoScored, FBref, Understat, ClubElo | pip | MIT code; source ToS still apply | 2026.43.0 (19 Oct 2026); 26 open issues | Per source |
| **ScraperFC / LanusStats / worldfootballR** | ScraperFC ships a UCL config (FBref 8, Sofascore 7) | Sofascore and FotMob shot maps | Browser or curl_cffi | Code licences; source ToS apply | ScraperFC 4.5.0 (Apr 2026, maintainer inactive); LanusStats 2.1.13 (Oct 2026); **worldfootballR archived** | Per source |

Sources for the table: [soccerdata releases](https://github.com/probberechts/soccerdata/releases), [PyPI soccerdata](https://pypi.org/project/soccerdata/#history), [soccerdata #977](https://github.com/probberechts/soccerdata/issues/977), [worldfootballR](https://github.com/JaseZiv/worldfootballR), [PyPI lanusstats](https://pypi.org/pypi/lanusstats/json), [StatsBomb competitions.json](https://raw.githubusercontent.com/statsbomb/open-data/master/data/competitions.json), [Pappalardo et al. 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6817871), plus the citations in the sections above.

No source shares IDs with another, so the cross-source join must be built. Use **(kick-off date in UTC, home team, away team)** over a hand-curated `team_xref`, about 36 league-phase clubs plus play-off and qualifier sides. It holds the ESPN, Sofascore, UEFA and football-data ids plus the ClubElo and Understat name strings. A `player_xref` is matched within each match on team, normalised name and shirt number, with a manual-override seed. This crosswalk is small, hand-made and contains no provider payload, so it is safe to commit. It is also a good demonstration of the data engineering involved.

## StatsBomb trains the xG model; seven shared features carry it to Sofascore

**StatsBomb Open Data is the best freely licensed xG training set.** A community extraction counts **88,023 shots and 9,790 goals** across 21 competitions. Each shot has location, body part, technique, type, play pattern, `under_pressure` and `statsbomb_xg` ([HF dataset card](https://huggingface.co/datasets/FelixCS3/statsbomb-open-data-shots)). That count is a mid-2025 snapshot and probably understates the corpus after the May 2026 drop of 771 women's-league matches ([Hudl blog](https://www.hudl.com/blog/statsbomb-free-womens-data-wsl-ligaf-bundesliga-seriea-nwsl)). The README requires crediting StatsBomb and using its logo ([statsbomb/open-data](https://github.com/statsbomb/open-data)). The governing `LICENSE.pdf` could not be read, so its non-commercial and no-redistribution terms are **unverified**. The Hugging Face mirror's CC BY-SA label conflicts with them and should be ignored.

**Wyscout's 2019 public set** (CC BY 4.0, 1,941 matches) is the right portability test. It uses a different provider, a different coordinate system and a permissive licence ([Pappalardo et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC6817871)).

The model must use only features that both StatsBomb and the 2024/25 shot source share. Freeze frames, pressure, technique and one-on-one flags therefore drop out. Community benchmarks show that this costs little:

| Model | Log loss | AUC |
|---|---|---|
| Logistic regression on StatsBomb hold-out | 0.2602 | 0.807 |
| StatsBomb's own xG, same shots | 0.2577 | 0.811 |

([anthony07-max/football-xg-model](https://github.com/anthony07-max/football-xg-model)). Gradient boosting on 88k shots reached AUC 0.805, against 0.820 for StatsBomb xG ([HF card](https://huggingface.co/datasets/FelixCS3/statsbomb-open-data-shots)). Repos report that boosting does not beat logistic regression on these smooth, monotone features. These are community numbers with differing splits, not peer-reviewed results. A reasonable target is **AUC 0.77–0.80 and log loss 0.26–0.28**.

| Feature | StatsBomb (train) | Sofascore (UCL 24/25, unverified) | WhoScored/Opta (bonus) | FotMob (excluded) |
|---|---|---|---|---|
| x, y to metres (105×68) | `x×105/120`, `y×68/80` | `(100−x)/100×105`, `y/100×68`; check that penalties land at about 11 m | `x/100×105`; y-flip to verify | Already metres if the 105×68 assumption holds |
| Distance, goal-mouth angle | Derived | Derived | Derived | Derived |
| Body part (foot / head / other) | `shot_body_part` | `bodyPart` | Opta qualifier | `shotType` |
| Open play | `play_pattern` Regular | `regular` / `assisted` | qualifier | `RegularPlay` |
| Counter | "From Counter" | `fast-break` | qualifier | `FastBreak` |
| Corner / indirect set piece / throw-in | "From Corner" / "From Free Kick" + Open Play / "From Throw In" | `corner` / `set-piece` / `throw-in-set-piece` | qualifiers | `FromCorner` / `SetPiece` / `ThrowInSetPiece` |
| Direct free kick | `shot_type` Free Kick | `free-kick` | qualifier | `FreeKick` |
| Penalty | `shot_type` Penalty; constant about 0.76–0.79 | `penalty` | qualifier | `Penalty` |
| Assisted flag (optional) | `key_pass_id` present | `assisted` situation | `related_event_id` | n/a |
| Benchmark xG | `statsbomb_xg` | `xg`, `xgot` | none (unverified) | `expectedGoals` |

Coordinate conventions draw on the [StatsBomb shot dataset card](https://huggingface.co/datasets/FelixCS3/statsbomb-open-data-shots) and [mplsoccer's pitch comparison](https://mplsoccer.readthedocs.io/en/latest/gallery/pitch_setup/plot_compare_pitches.html). The Sofascore and FotMob field names are background knowledge, so a live payload is the first thing to check.

Big-chance flags should be avoided. StatsBomb has no equivalent, and the flag is judged after the event, which risks leakage. The external validation that gives the project its narrative is a comparison of the model's per-shot predictions on UCL 2024/25 with Sofascore's own `xg`, plus a check that summed xG lands near the 618 actual goals.

## Ranked recommendation, repo posture and day-1 spikes

| Role | Recommendation | Why | Fallback |
|---|---|---|---|
| Primary match source | **ESPN site API** (bronze), reconciled to **openfootball** (committed seed) | Verified first-hand; lineups and box scores; no key | API-Football free (league 2, season 2024), if the window holds |
| Primary shot/event source | **Sofascore shot map**, local-only | Only free per-shot source with provider xG that is not explicitly prohibited | WhoScored events (bonus; heavier legal and technical load); otherwise ESPN shot counts only |
| xG training | **StatsBomb Open Data** via statsbombpy at runtime | Largest, richest free set | Wyscout 2019 (CC BY 4.0) as a portability test |
| Enrichment | **ClubElo** website JSON, or self-computed Elo from results; **Understat** domestic xG for big-5 clubs; UEFA locally as a cross-check | Strength priors for simulation | Elo fitted on ESPN plus domestic results |
| Infeasible | FBref xG; Understat UCL; StatsBomb UCL 24/25; any openly licensed UCL 24/25 event data; FotMob in a public repo; tracking data | Removed, uncovered, prohibited or nonexistent | n/a |

The legal and ethical posture should follow one rule: **commit code and derived artefacts, never provider payloads.** This is a practical judgement, not legal advice.

What to commit:

- Extractors, dbt models, schemas and tests.
- The openfootball seed.
- `team_xref` and `player_xref`.
- Model code, coefficients and calibration plots.
- Aggregated gold marts, such as team-season and match-level xG totals from the project's own model.
- Superset dashboard definitions.

What to keep out (gitignored on DuckDB, and in a private Unity Catalog volume on Databricks):

- Every raw ESPN, Sofascore, WhoScored, UEFA and API-Football response.
- Row-level provider xG.
- Any StatsBomb JSON; fetch it at runtime with attribution and the logo.

Do not ship Cloudflare or CAPTCHA bypass code. The soccerdata solver exists, but using it weakens any good-faith argument, and in a public repo it reads as an instruction manual. If Sofascore is reachable only by defeating a challenge, drop it rather than escalate. Leave FotMob out entirely. The README should name each source, state that the project is non-commercial and educational, and note that FBref-era xG pipelines are no longer reproducible.

Run these spikes on day 1, before writing the dbt models:

| # | Spike (about 30–60 min each) | Pass criterion | If it fails |
|---|---|---|---|
| 1 | Pull the ESPN scoreboard for every UCL date of 2024/25 and count events; open one league-phase match, one play-off and the final | 189 events; rosters and box scores present | Switch to API-Football free |
| 2 | Fetch one Sofascore shot map (the final) with a normal browser-like session | Shots returned without solving a challenge; fields and orientation confirmed (penalties at about 11 m) | Drop UCL per-shot xG; score the model on StatsBomb hold-out only |
| 3 | Read StatsBomb `LICENSE.pdf`; load all competitions via statsbombpy; count shots | Terms allow public non-commercial code plus derived outputs | Use Wyscout CC BY 4.0 as the training set |
| 4 | Find ClubElo ratings for all 36 clubs at 2024-09-01 from the website JSON | Complete coverage | Fit your own Elo on results |
| 5 | Optional: call API-Football `/leagues?id=2` with a free key | Season 2024 has events, lineups and player stats | Stay on ESPN |
| 6 | Optional: open WhoScored once in a manual browser to see the UCL stage structure | Stages are visible | Drop full-event ambitions |

## The simulator is the safest week-one bet; player roles the riskiest

The **Dixon-Coles/Poisson tournament simulator with Monte Carlo** is best supported. It needs only scores (ESPN and openfootball, both verified or public domain) and a strength prior (ClubElo or self-fitted Elo). It can replay the full 36-team league phase, the play-off and the two-legged knockouts, and backtest predictions against PSG's actual title.

Its one weakness is sample size. Each club plays only 8 to 17 UCL matches, so attack and defence parameters fitted on UCL results alone will be noisy. Anchor them on Elo, or add domestic results, rather than fitting the 189 matches in isolation.

The **match outcome model** shares the same inputs and adds ESPN box-score features. With 189 matches, though, its evaluation (Brier score, ranked probability score) will have wide error bars. Present it as a calibrated baseline rather than a headline.

The **xG model** gives the best portfolio return. Training on StatsBomb is clean and reproducible, the benchmarks are known, and a Wyscout portability test strengthens it. Whether it can be applied to UCL depends entirely on spike 2.

**Player similarity and roles** is the weakest fit. ESPN player stats amount to shots, goals, assists, saves and fouls. Meaningful role clustering needs passing and carrying volumes that only WhoScored's events supply, and that is the most legally and technically fragile source. The UCL sample is also small: about 4,500–5,000 shots across all players, an estimate. Treat it as a stretch goal, or build it on StatsBomb competitions instead of UCL 2024/25.

## Conclusion

The 2026 shift reverses the usual hierarchy for hobbyist football analytics. The sources with the richest data (FotMob, WhoScored, FBref's Opta tables) are now the least usable in public. The thinnest, most permissive sources (openfootball, ESPN's box scores, StatsBomb's historical corpus) carry the reproducible core. A one-week project should be designed around that inversion. The pipeline's committed, reproducible path runs end to end on legally clean or verified-open data. Provider shot data is an optional bronze-layer plug-in that the gold marts can live without.

That structure also makes a stronger portfolio story than a scraped xG table would. It shows source triage, a hand-built ID crosswalk and an xG model trained on one provider and validated against another. It also shows awareness of the January 2026 FBref removal, which made a generation of tutorials non-reproducible.
