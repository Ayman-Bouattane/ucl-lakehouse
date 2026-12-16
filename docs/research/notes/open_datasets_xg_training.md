# Open and community datasets for UCL 2024/25, and the best open dataset for training an xG model

Research date: 2026-12-16. Sources are documentation and listing pages only; no datasets were downloaded. "UNVERIFIED" marks claims that come from background knowledge or that no page fetched in this session confirmed.

## Q1. Ready-made UCL 2024/25 datasets (Kaggle, GitHub, Hugging Face, data.world)

### Takeaway
No ready-made, openly licensed shot-level or event-level dataset for the whole UCL 2024/25 season turned up. What exists is (a) results and fixtures (openfootball, public domain), (b) player aggregate tables scraped from UEFA.com or FBref (Kaggle), and (c) scraper code (GitHub) that can rebuild a shot table from FotMob, WhoScored or Sofascore. In practice the 2024/25 UCL shot table has to be built by the project itself, and redistribution rights for it are unclear.

### Cited Findings
- **Kaggle: "UEFA Champions League 2025 | Players Data"** (user `pabloramoswilkins`). A single CSV of about 5 MB covering the 2025 (2024/25) campaign. Listed fields include minutes played, assists, corners, offsides, penalties scored, club, nationality and age. Its description says it was compiled from official UEFA statistics and scraped from the Champions League website. Search snippets noted that its file labels and descriptions don't fully agree. — [Kaggle](https://www.kaggle.com/datasets/pabloramoswilkins/ucl-2025-players-data) (via search snippet; the page itself would not render, so upload date, licence and row count are UNVERIFIED)
- **Kaggle: "FC Barcelona Champions League 24/25 Stats"** (user `aliratel01`). Barcelona only, scraped from FBref, and the page says it is not fully cleaned. — [Kaggle](https://www.kaggle.com/datasets/aliratel01/fc-barcelona-champions-league-2425-stats)
- **Kaggle: "Football Players Stats (2024-2025)"** (user `hubertsidorowicz`). Big-5 domestic leagues from FBref, not UCL-specific. — [Kaggle](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025)
- **No Kaggle dataset with UCL 2024/25 shot-level data** came up in targeted searches. — [search result summary; no matching dataset page found]
- **No Hugging Face dataset for UCL 2024/25** came up (none of 13 results were on huggingface.co). — [search; no HF page found]
- **GitHub: openfootball/champions-league.** Free, open, public-domain data with a 2024-25 folder. Results and fixtures only, no shots or xG. — [GitHub openfootball/champions-league](https://github.com/openfootball/champions-league)
- **GitHub: RShiri/XUCL.** A UCL analytics project whose schedule comes from FotMob's public feed (league id 42), with an openfootball fallback. Per-match data is scraped from WhoScored and FotMob (`scrape_whoscored.py`, `run_match.py`, `backfill.py`). Its README lists 2022/23, 2023/24, 2024/25 and 2025/26 as complete and 2026/27 as in progress. xG comes from its own model ("never another provider's"), but the training data isn't documented. No licence is stated, and the shot fields aren't listed in the README. It has 56 commits. — [GitHub RShiri/XUCL](https://github.com/RShiri/XUCL)
- **GitHub scrapers for Sofascore.** `ScrapeUnblocker/sofascore-scraper` exports a match's shot map to CSV and has an example that builds a shot-level xG dataset, but it relies on a paid unblocker API. `bugrahansss/sofascore-scraper` returns match-level xG and shot totals, not shot coordinates. — [ScrapeUnblocker](https://github.com/ScrapeUnblocker/sofascore-scraper); [bugrahansss](https://github.com/bugrahansss/sofascore-scraper)
- **soccerdata (Python) removed FotMob support at FotMob's request.** It still supports Sofascore and WhoScored. — [soccerdata releases](https://github.com/probberechts/soccerdata/releases) (via search summary)
- **TIB "UCLData"** describes UEFA Champions League games over roughly the past six years. Whether 2024/25 is included was not confirmed. — [TIB](https://service.tib.eu/ldmservice/dataset/bibtex/ucldata)
- **Season context for sanity checks:** UEFA reports 189 matches and 618 goals in UCL 2024/25. Squawka reports a single-season record of 319 shots by PSG. — [UEFA stats](https://www.uefa.com/uefachampionsleague/history/seasons/2025/statistics); [Squawka](https://www.squawka.com/us/champions-league-shot-stats/)

### Inferences
- With 189 matches and roughly 25 shots per match, a full UCL 2024/25 shot table would be about 4,500–5,000 shots. This is an inference, not a sourced count. It is far too small to train a reliable xG model on its own, so it is better used as the application and evaluation set.
- Scraped FotMob, Sofascore or WhoScored data is subject to those sites' terms. FotMob's request to soccerdata suggests it objects to scraping. For a public portfolio, the safer pattern is to publish the scraping code and the derived aggregates or model outputs rather than re-host raw scraped shot tables. That is a judgement call, not legal advice.
- The only cleanly licensed UCL 2024/25 asset found is openfootball's results (public domain). It is useful as the backbone for match ids and dates.

### Gaps
- data.world was not searched. No UCL 2024/25 listing came up in general searches.
- Exact upload dates, licences and row counts of the Kaggle datasets could not be read, because Kaggle pages don't render without JavaScript.
- A full Kaggle search for "UCL 2024-25 match results" or "UCL events" datasets may find more uploads. Only player-level and Barcelona-only uploads surfaced.

## Q2. StatsBomb Open Data: coverage (incl. UCL), size, licence, shot fields, 360

### Takeaway
StatsBomb (now Hudl Statsbomb) Open Data has **no UCL 2024/25 matches**. Its Champions League entries are 18 historical seasons, mostly finals only (about 594 shots in total). Across all competitions there are about **88,000 shots (about 9,800 goals)** with rich shot attributes, StatsBomb's own xG and, for some tournaments, freeze frames and 360 data. This makes it the best free shot dataset for training xG, under a non-commercial and attribution-required agreement.

### Cited Findings
- **Competitions in `data/competitions.json`, as fetched 2026-12-16:**
  - Champions League: 18 seasons listed. They are 2018/19, 2017/18, 2016/17, 2015/16, 2014/15, 2013/14, 2012/13, 2011/12, 2010/11, 2009/10, 2008/09, 2006/07, 2004/05, 2003/04, 1999/2000, 1972/73, 1971/72 and 1970/71. None has `match_available_360`.
  - La Liga: 2004/05–2020/21 plus 1973/74, with 360 for 2020/21 only.
  - 1. Bundesliga: 2023/24 (360) and 2015/16.
  - Ligue 1: 2022/23 and 2021/22 (both 360) and 2015/16.
  - Premier League: 2015/16 and 2003/04.
  - Serie A: 2015/16 and 1986/87.
  - FIFA World Cup: 2022 (360) and 2018.
  - UEFA Euro: 2024 and 2020 (both 360).
  - AFCON 2023 (360) and MLS 2023 (360).
  - Copa America 2024.
  - Women's tournaments: Women's Euro 2025 and 2022 (both 360), and Women's World Cup 2023 (360) and 2019.
  - Women's leagues: FA WSL, Liga F, Frauen-Bundesliga and Serie A Women (all 2023/24), and NWSL 2023 and 2018.
  - Smaller entries: Indian Super League 2021/22, Copa del Rey, Liga Profesional, North American League 1977, FIFA U20 WC 1979 and Europa League 1988/89.
  - Most recent `match_updated` in the file is 2026-05-26. The newest season is UEFA Women's Euro 2025.

  — [competitions.json](https://raw.githubusercontent.com/statsbomb/open-data/master/data/competitions.json)
- **Latest releases:**
  - 30 July 2025: free Women's Euro 2025 event and 360 data. — [Hudl blog](https://www.hudl.com/blog/hudl-statsbomb-free-euro-2025-data)
  - 27 May 2026: five complete women's domestic leagues (WSL, Serie A Women, Frauen-Bundesliga and Liga F for 2023/24, plus NWSL 2023). This is 771 matches, 62 teams and 1,500 players, described as "one of our largest single drops of free football data to date". — [Hudl blog](https://www.hudl.com/blog/statsbomb-free-womens-data-wsl-ligaf-bundesliga-seriea-nwsl)
  - No later 2026 release was found. Hudl blog listings seen ended in early June 2026. — [search summary](https://www.hudl.com/blog/elite/statsbomb)
- **Shot volume (community extraction):** the Hugging Face dataset `ClementeH/statsbomb-open-data-shots` (duplicated as `FelixCS3/...`) has **88,023 shots, 9,790 goals (11.1%)**, from 21 competitions, 48 seasons and 308 teams. Shot dates run from 1958-06-24 to 2025-07-27.
  - Largest competitions by shots: La Liga 21,210, Premier League 10,837, Ligue 1 10,346, Serie A 10,033, Bundesliga 8,747, FA WSL 8,321, men's World Cup 3,904, Women's World Cup 2,994, Euro 2,629, **Champions League 594**.
  - It is labelled CC BY-SA 4.0 on Hugging Face, which conflicts with StatsBomb's own non-commercial user agreement. Treat the upstream StatsBomb terms as governing.
  - Fields: match_id, competition_name, season_name, match_date, team, player, x, y, distance_to_goal, angle_to_goal, under_pressure, shot_outcome_name, shot_body_part_name, shot_technique_name, shot_type_name, play_pattern_name, xg_statsbomb, is_goal.

  — [HF dataset card](https://huggingface.co/datasets/FelixCS3/statsbomb-open-data-shots)
- **Coordinates:** StatsBomb uses a 120×80 pitch with the goal centre at (120, 40), per the HF card's build notes. Coordinates are reported as if the team attacks left to right. — [HF dataset card](https://huggingface.co/datasets/FelixCS3/statsbomb-open-data-shots); [soccermatics issue](https://github.com/jogall/soccermatics/issues/15)
- **Licence and attribution:**
  - The repo README says the data is free for research projects and for people with a genuine interest in football analytics. Users must "state the data source as StatsBomb and use our logo" from the Media Pack.
  - The licence itself is in `LICENSE.pdf`, a 161 KB file whose contents could not be rendered for this survey.

  — [statsbomb/open-data](https://github.com/statsbomb/open-data); [LICENSE.pdf page](https://github.com/statsbomb/open-data/blob/master/LICENSE.pdf)
  - UNVERIFIED (background knowledge): the PDF is a user agreement that allows non-commercial use, requires attribution, and restricts commercial use and redistribution beyond the agreement. Confirm by reading the PDF before publishing.
- **360 data:** available only for selected matches, in the `three-sixty/` folder keyed by match id. — [statsbomb/open-data](https://github.com/statsbomb/open-data)
  - Per competitions.json, the seasons with 360 are Bundesliga 2023/24, La Liga 2020/21, Ligue 1 2021/22 and 2022/23, MLS 2023, AFCON 2023, World Cup 2022, Euro 2020 and 2024, Women's Euro 2022 and 2025, and Women's World Cup 2023. — [competitions.json](https://raw.githubusercontent.com/statsbomb/open-data/master/data/competitions.json)
  - Derived "360 metrics" are not in Open Data; only paying customers get them. — [search summary of Hudl Euro 2025 post](https://www.hudl.com/blog/hudl-statsbomb-free-euro-2025-data)
- **Shot fields:** location, body part, technique, type (open play, free kick, penalty, corner), play pattern, under_pressure and `statsbomb_xg` are confirmed by the HF field list. — [HF dataset card](https://huggingface.co/datasets/FelixCS3/statsbomb-open-data-shots)
  - UNVERIFIED (background knowledge of the StatsBomb event spec): `shot.freeze_frame` (positions of the players around the shooter at the moment of the shot, with teammate flag) is included for most open-data shots, not just 360 matches. Other per-shot fields are `first_time`, `one_on_one`, `open_goal`, `aerial_won`, `follows_dribble`, `deflected`, `key_pass_id` and `end_location`.
- **Feature pull-through:** the companion `statsbombpy` (Python) and `StatsBombR` packages load the data directly. — [Hudl blog](https://www.hudl.com/blog/statsbomb-free-womens-data-wsl-ligaf-bundesliga-seriea-nwsl)

### Inferences
- The 594 UCL shots across 18 seasons work out to about 33 per season, which fits finals-only coverage (about 1 match per season). This matches the historical "UCL finals only" pattern. UCL 2024/25 is not present.
- For a training set, use all men's senior competitions (about 70k+ shots), or all competitions. Gender as a covariate is optional; some practitioners pool them.
- Because the agreement is non-commercial, a public GitHub portfolio is a typical use. The repo should include StatsBomb attribution and logo, and should not re-host bulk raw JSON. Instead it can point to the repo and load the data at runtime via statsbombpy.

### Gaps
- The exact wording of LICENSE.pdf could not be read.
- An official StatsBomb count of total open-data matches or shots was not found. 88,023 is a community count as of a mid-2025 snapshot, so it likely predates the May 2026 women's-league drop or only partly includes it. The HF card lists FA WSL at 8,321 shots, which suggests some WSL seasons are included.
- The `competitions.json` fetch reported "19 seasons" for the Champions League but listed 18. The precise number is unverified.

## Q3. Other open event and tracking datasets

### Takeaway
The only other large, cleanly licensed shot source is the **Wyscout public dataset (Pappalardo et al., 2019, CC BY 4.0)**: 1,941 matches and about 3.25M events from 2017/18. It is more permissive than StatsBomb but has coarser shot attributes and no freeze frames. Tracking samples (SkillCorner, Metrica) are too small for xG training.

### Cited Findings
- **Wyscout / Pappalardo et al. (Scientific Data, 2019):**
  - Size: 1,941 matches (EPL, La Liga, Serie A and Ligue 1 at 380 each, Bundesliga 306, World Cup 2018 64, Euro 2016 51), 3,251,294 events and 4,299 players. The five leagues cover 2017/18.
  - Licence: CC BY 4.0 for the data, CC0 for the metadata.
  - Coordinates: 0–100 percentages from the attacking team's perspective.
  - Shot tags: goal, accurate, not accurate, blocked, opportunity and assist, plus the shot end position.
  - Caveat: events are tagged by humans and quality control is sample-based.

  — [PMC paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC6817871)
- **Figshare** collection "Soccer match event dataset": 5 versions, latest 2020-01-28. The matches archive is about 630 kB. A CC BY 4.0 mirror is on GitHub. — [figshare](https://figshare.com/collections/_/4415000); [matches.zip](https://figshare.com/articles/Matches/7770422); [GitHub mirror](https://www.github.com/octosport/wyscout-soccer-match-event-dataset)
  - UNVERIFIED (background knowledge): the Wyscout event tags also include body part (left foot 401, right foot 402, head/body 403), counter-attack (1901) and situational tags. The number of shots is about 40–45k.
- **SkillCorner Open Data:**
  - Current release: 10 matches of broadcast tracking plus derived "Dynamic Events", from the 2024/25 Australian A-League.
  - Data quality: not manually corrected, and only about 14 of 22 players are visible per frame on average.
  - Licence: MIT, per an Ecosyste.ms index. Not verified on the repo.

  — [SkillCorner Open Data](https://skillcorner.github.io/opendata/); [Ecosyste.ms](https://awesome.ecosyste.ms/projects/github.com%2FSkillCorner%2Fopendata)
- **Metrica sample-data:** a handful of anonymised sample games with tracking and events, plus links to 9 SkillCorner broadcast-tracking games for the Friends of Tracking initiative. — [metrica-sports/sample-data](https://github.com/metrica-sports/sample-data)
- **Hudl Statsbomb** also has a separate `amf-open-data` repo, for American football, not soccer. — [statsbomb/amf-open-data](https://github.com/statsbomb/amf-open-data)
- **Hudl news, December 2025:** a new API maps Hudl Statsbomb data ids to Hudl Wyscout data ids. This is a commercial API, not open data. — [search summary](https://www.hudl.com/blog/elite/statsbomb)

### Inferences
- **Best choice for xG training:** StatsBomb Open Data (largest shot count, richest shot fields, provider xG as a benchmark).
- **Wyscout 2017/18** is a good secondary or validation set. It allows commercial reuse under CC BY 4.0 and its 0–100 coordinates resemble Sofascore's. Training on both, or validating a StatsBomb-trained model on Wyscout, would test portability across providers. That is a strong portfolio story.
- **Metrica and SkillCorner** are irrelevant for xG labels; there are too few matches.

### Gaps
- The Wyscout events archive size and exact shot count were not found in the fetched pages.
- Metrica's own sample-data licence was not confirmed.
- No new 2025–2026 open men's event release other than StatsBomb's was found. The Hudl Wyscout public set has not been refreshed since 2020.

## Q4. Feature mapping StatsBomb to FotMob/Sofascore shot maps, coordinate conversion, modelling approach and benchmarks

### Takeaway
Train a "transferable" xG model on StatsBomb using only features also present in FotMob and Sofascore shot maps: distance and angle from (x, y), body part (foot vs head/other), situation (open play, fast break, corner, set piece, direct free kick, penalty), and possibly assisted or big-chance flags. Freeze frames, pressure and technique must be dropped. Logistic regression or gradient boosting on these features typically reaches **AUC of about 0.78–0.80 and log loss of about 0.26–0.28**, against StatsBomb xG at about 0.80–0.82 AUC. Location-only models score lower.

### Cited Findings
- **Benchmarks (community repos, not peer reviewed; splits differ):**
  - Logistic regression scored log loss 0.2602 / AUC 0.807, against StatsBomb xG at 0.2577 / 0.811, on 11,585 held-out shots. — [anthony07-max/football-xg-model](https://github.com/anthony07-max/football-xg-model) (via search summary)
  - Another logistic regression scored 0.2525 / 0.7979, against StatsBomb xG at 0.2522 / 0.7959. — [search summary of StatsBomb-open-data xG repos](https://github.com/chihab46/contextual-xg)
  - Adding features step by step: distance + angle only gave log loss 0.2783. Adding freeze-frame defender and keeper features gave 0.2605 (AUC 0.781). Adding curve terms gave 0.2577 (AUC 0.785). StatsBomb xG scored 0.2525 / 0.795. — [search summary](https://github.com/chihab46/contextual-xg)
  - On a World Cup 2022 hold-out, logistic regression scored 0.285 / 0.777, against StatsBomb xG at 0.267 / 0.815. — [search summary of community repos](https://github.com/nicholasmullen/statsbomb-xg-model)
  - Repos report that gradient boosting did not beat logistic regression; with about 1,500 goals and smooth, monotone relationships, there is little extra to find. — [search summary](https://github.com/anthony07-max/football-xg-model)
  - HF dataset card: GradientBoosting with 9 features reached ROC-AUC 0.8047, against StatsBomb xG at 0.8198, on 88k shots. — [HF card](https://huggingface.co/datasets/FelixCS3/statsbomb-open-data-shots)
  - On World Cup 2018 only (1,172 non-penalty shots), freeze-frame features raised AUC from 0.69 to 0.85. Final logistic regression: AUC 0.849, log loss 0.217, Brier 0.060. Gradient boosting overfit (AUC 0.706). — [lethrelldouglas/soccer-xg-model](https://github.com/lethrelldouglas/soccer-xg-model)
  - Caveat: StatsBomb's model also sees defender and goalkeeper positions, so it is a ceiling rather than a like-for-like comparison. — [search summary](https://github.com/anthony07-max/football-xg-model)
- **FotMob shot maps:** FotMob match data returns every shot with xG, xG on target (xGOT), pitch position, shot type and situation. The UCL league id is 42. — [ScrapeUnblocker FotMob guide](https://www.scrapeunblocker.com/scrapers/fotmob/) (third party); [RShiri/XUCL](https://github.com/RShiri/XUCL)
- **Pitch conventions:** mplsoccer supports the statsbomb, opta, tracab, skillcorner/secondspectrum, wyscout, metricasports, uefa and custom pitch types. Some have an inverted y-axis (`pitch.dim.invert_y`) or a centre origin. 105×68 m is the usual metric size. — [mplsoccer pitch comparison](https://mplsoccer.readthedocs.io/en/latest/gallery/pitch_setup/plot_compare_pitches.html); [pace-of-play thesis](https://ethann-shen.github.io/pace-of-play-thesis21/data.html)
- **0–100 percentage coordinates from the attacking perspective** (Wyscout convention): [PMC paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC6817871)
- **Field-level details for FotMob and Sofascore** (UNVERIFIED, background knowledge; check against a live JSON payload before relying on them):
  - **FotMob `shotmap`** items:
    - `x`, `y`: metres on a 105×68 frame, with the shooter's team attacking towards x = 105.
    - `eventType`: Goal, Miss, AttemptSaved, Post.
    - `situation`: RegularPlay, FastBreak, FromCorner, SetPiece, FreeKick, ThrowInSetPiece, Penalty.
    - `shotType`: LeftFoot, RightFoot, Header, OtherBodyPart.
    - Flags: `isBlocked`, `isOnTarget`, `isOwnGoal`.
    - Values: `expectedGoals`, `expectedGoalsOnTarget`.
    - Context: `period`, `min`, `playerId`, `teamId`.
  - **Sofascore `shotmap`** items:
    - `playerCoordinates {x, y, z}`: percentages of the pitch, where x is measured from the goal being attacked (small x means close to goal) and y runs 0–100 across the width.
    - `shotType`: goal, miss, save, block, post.
    - `situation`: regular, assisted, fast-break, corner, set-piece, free-kick, throw-in-set-piece, penalty.
    - `bodyPart`: right-foot, left-foot, head, other.
    - Other fields: `goalMouthLocation`, `xg`, `xgot`, `time`.
  - **WhoScored (Opta)** shots use 0–100 Opta coordinates and Opta qualifiers, including body part, big chance, assisted and situation. They are the richest of the three scraped sources and closest to StatsBomb.

### Inferences
- **Recommended shared feature set (StatsBomb mapped to FotMob, Sofascore and WhoScored):**
  1. **Distance to goal centre** and **goal-mouth opening angle**, computed in metres after converting every source to a common 105×68 frame:
     - StatsBomb: `x_m = x × 105/120`, `y_m = y × 68/80`. This is a linear rescale, since StatsBomb's 120×80 is not metric.
     - Sofascore: `x_m = (100 − x)/100 × 105` if x is measured from the attacked goal line, and `y_m = y/100 × 68`. Verify orientation and y flip empirically, for example by checking that penalties land at about 11 m.
     - FotMob: already in metres if the 105×68 assumption holds.
     - Wyscout/Opta: `x_m = x/100 × 105`, `y_m = (100 − y)/100 × 68` (Opta and Wyscout y directions differ; verify).

     mplsoccer's Standardizer (UNVERIFIED that it exists in current versions) or kloppy can automate provider conversions.
  2. **Body part:** foot vs head/other. Left vs right foot is available in all three but is weakly predictive without knowing the player's strong foot.
  3. **Situation:**
     - StatsBomb `shot_type` and `play_pattern` map to {open play, fast break/counter, corner, set piece (indirect), direct free kick, penalty}.
     - StatsBomb play_pattern "From Counter" maps to FotMob FastBreak and Sofascore fast-break.
     - "From Corner" maps to FromCorner / corner.
     - "From Free Kick" with shot_type Open Play maps to SetPiece; shot_type "Free Kick" maps to FreeKick.
     - "From Throw In" maps to ThrowInSetPiece.
     - Fit penalties separately or assign a constant (about 0.76–0.79).
  4. **Optional:** an assisted vs unassisted flag (Sofascore "assisted" situation; StatsBomb `key_pass_id` present). Big-chance flags exist in Opta and WhoScored, but StatsBomb has no direct equivalent and the flag is subjective and post-hoc, which risks leakage.
- **Lost information when applying to FotMob or Sofascore:**
  - Freeze frames, defender and goalkeeper positions, `under_pressure`, `first_time`, `one_on_one`, `open_goal`, technique (volley, lob), `follows_dribble`, and assist type (through ball, cross, cut-back).
  - These account for most of the gap from about 0.78 to about 0.82 AUC in the benchmarks above. Expect a location + body part + situation model to land around AUC 0.77–0.80 and log loss 0.27–0.28 on StatsBomb hold-out data.
- **Suggested modelling recipe:**
  - Logistic regression with spline or polynomial terms on distance and angle, plus categorical body part and situation, as a transparent baseline.
  - Then LightGBM or XGBoost with monotone constraints on distance.
  - Calibrate (reliability plot, Brier, log loss, ECE) using grouped or chronological splits by match.
  - Benchmark on the same shots against `statsbomb_xg`.
  - Optionally test portability on Wyscout 2017/18.
  - Finally, compare per-shot predictions on UCL 2024/25 against FotMob's and Sofascore's own `expectedGoals` (correlation, calibration of totals against actual goals: 618 goals in 189 matches). This works as an external validation and is a strong portfolio narrative.
- **Data engineering angle:** socceraction (SPADL/Atomic-SPADL converters for StatsBomb, Wyscout and Opta) and kloppy (StatsBomb, Wyscout, SkillCorner and Metrica loaders) can normalise training sources into one schema before feature engineering. This is background knowledge; the docs were not fetched in this session.
- **Domain shift caveats:**
  - Different providers tag "big chance", blocked-shot locations and situation differently.
  - StatsBomb open data is skewed to Barcelona/Messi La Liga seasons, finals and tournaments, plus women's football.
  - Consider reweighting, or limiting training to men's club competitions plus tournaments, and testing sensitivity.

### Gaps
- Official coordinate documentation for FotMob and Sofascore shot maps was not found. The field names and orientations above are UNVERIFIED and must be confirmed against real payloads.
- Peer-reviewed benchmark numbers (for example Robberechts & Davis 2020, "How data availability affects the ability to learn good xG models", or the socceraction papers) were not fetched in this session. The cited metrics come from GitHub community projects via search summaries, with differing splits.
- socceraction, kloppy and the mplsoccer Standardizer docs were not fetched in this session.
