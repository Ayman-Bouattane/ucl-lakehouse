# Project journal: UCL 2024/25 lakehouse

A running log of what was decided, built and learned, newest entries at the bottom of the log.
It replaces the old [`ucl-player-analytics`](https://github.com/Ayman-Bouattane/ucl-player-analytics) project (SQLite ETL + K-Means + dashboard).

---

## Current status

| | |
|---|---|
| **Phase** | ✅ **Project done** (2026-12-17). The one-week build is complete, the repo is public, `ucl-player-analytics` is archived, and the class report is written (kept local in `report/`, gitignored) |
| **Last updated** | 2026-12-17 |
| **Next step** | Roadmap (optional): simulator strengths fitted on xG, gradient-boosted match model with SHAP, player similarity |
| **Waiting on you** | Register at statsbomb.com/resource-centre (their licence asks for it) |

---

## Decisions

| Date | Area | Decision | Why |
|---|---|---|---|
| 2026-12-16 | Season | UCL 2024/25 (PSG 5-0 Inter, 31 May 2025) | Most recent full season, new 36-team league-phase format |
| 2026-12-16 | Architecture | Medallion lakehouse: bronze (raw, append-only) → silver (typed, deduplicated, matched across sources) → gold (star schema + ML outputs) | Standard pattern that shows end-to-end data engineering |
| 2026-12-16 | Orchestration | Apache Airflow (docker compose), dbt models rendered as Airflow tasks via astronomer-cosmos | Already in the CV; Cosmos gives one task per model, with lineage |
| 2026-12-16 | Transforms | dbt with two targets: **DuckDB** (dev + CI) and **Databricks Free Edition** (prod); dialect gaps bridged with dbt cross-database macros | Fast and free to run locally; adds Databricks to the CV next to Snowflake |
| 2026-12-16 | Dashboard | **Apache Superset** container reading the gold layer; ML outputs are precomputed into gold tables | More advanced BI platform than Streamlit/Metabase; models are run by Airflow, not by the BI tool |
| 2026-12-16 | ML tracking | MLflow (local file store in dev, managed on Databricks in prod) | Experiment tracking and a model registry |
| 2026-12-16 | Repo | New repo (`ucl-lakehouse`, name not final), archive `ucl-player-analytics`, update the profile README link | Clean history; the old project stays reachable |
| 2026-12-16 | Scope | One-week cut: **tournament simulator** + **xG model** | Best fit between data that's actually available and portfolio value |
| 2026-12-16 | Data sources | See the table below | Result of the source survey |
| 2026-12-16 | Versions | Airflow 3.4.1 (LocalExecutor), Superset 6.1.0 (py312 image), MLflow 3.18.1, Postgres 17, dbt-core 1.12.7 + dbt-duckdb 1.12.0 + dbt-databricks 1.13.1, DuckDB 2.0.1, Cosmos 1.16.0 | Latest stable releases on the day. dbt-core is capped below 1.12.8 by dbt-databricks |
| 2026-12-16 | Bronze storage | Local files under `data/bronze/` in dev, a Unity Catalog volume in prod. No MinIO/S3 container | Keeps the local stack lean (5 long-running containers); the prod lake layer is Databricks itself |
| 2026-12-16 | Serving | Superset reads a read-only snapshot (`ucl_serving.duckdb`) that the DAG's last task publishes, never the dbt working file | DuckDB allows one writer per file; dashboards must not block or lock dbt runs |
| 2026-12-16 | dbt layout | dbt runs from its own virtualenv in the Airflow image; schemas are fixed to `ucl_bronze` / `ucl_silver` / `ucl_gold` on both targets | Keeps dbt and Airflow dependencies apart; same schema names in dev and prod |
| 2026-12-16 | GitHub | Repo created **private** for now; made public at the end of the week (done 2026-12-17) | Avoids showing a half-built project; one command to flip |
| 2026-12-16 | Team-strength prior | **ClubElo dropped** → 2024 UEFA club coefficients for all 36 clubs (from Wikipedia's league-phase seeding table, CC BY-SA) as the simulator's prior; Dixon-Coles fitted on UCL results with shrinkage toward that prior | ClubElo's API is unreachable and its site is now a JS app; coefficients are the official pot-seeding numbers and can be committed with attribution |
| 2026-12-16 | Sofascore | **Dropped.** The xG model is trained on StatsBomb and tested on Wyscout; UCL 2024/25 shot-level xG moves to the roadmap | It blocks automated access, and the project ships no bypass code. The simulator doesn't depend on it |
| 2026-12-16 | Bronze format | Gzipped JSONL per `source/dataset/ingest_date=`; each line is an envelope (`_source`, `_dataset`, `_source_url`, `_ingested_at`) around the untouched `payload`. Atomic writes + a `_SUCCESS.json` manifest; re-runs skip complete partitions (`force` param to override) | Silver can always be rebuilt from bronze; DuckDB `read_json` and Databricks `read_files` both read it; reading `payload` as JSON avoids giant inferred schemas |
| 2026-12-16 | Ingestion contracts | Each ingester raises if the source breaks its contract (ESPN ≠ 189 matches or missing lineups, openfootball ≠ 189, coefficients ≠ 36 across 4 pots, Wyscout ≠ 7 competitions or MD5 mismatch) | Fail loudly at the door instead of loading bad data downstream |
| 2026-12-16 | Text sources | openfootball (Football.TXT) and Wikipedia (wikitext) are parsed mechanically in Python at ingestion, with the raw file kept next to the parsed records; the Wikipedia revision ID is pinned | SQL can't parse these formats; keeping the raw file and revision makes the numbers reproducible |
| 2026-12-16 | **UCL 2024/25 shots: ESPN commentary** | Parse every shot from ESPN's match commentary (already in bronze): coordinates + body part / situation / assist type from the fixed commentary template. The xG model is applied to UCL 2024/25 again, so this **comes back off the roadmap** | 4,758 shots with location in 188/189 matches (95.9% of ESPN box-score shots), from a source we already use with no scraping |
| 2026-12-16 | Shared pitch frame | All shot sources converted to one 105 × 68 m frame, attacked goal at x = 105. ~~Straight rescale~~ → **piecewise-linear mapping between pitch landmarks** (goal line, six-yard line, penalty spot, box edge, halfway; posts, six-yard and box sides) per provider, in `macros/pitch_frame.sql` (changed on day 6) | Lets one xG model train on StatsBomb and score Wyscout and ESPN shots. Provider grids aren't proportional to metres (see day 6). Enforced by a test anchored on the penalty spot (94 m, now within 1 m) |
| 2026-12-16 | Team crosswalk | Hand-checked seed `team_crosswalk.csv`: our `team_key` ↔ ESPN id ↔ openfootball name ↔ Wikipedia name, with our own unique `team_code` | Names differ across every source; ESPN even gives Benfica and Slovan Bratislava the same abbreviation (SLB) |
| 2026-12-16 | Cross-database dbt | Engine-specific SQL lives only in `macros/cross_db.sql` (`bronze_files`, `json_str`, `json_unnest`, `iso_to_utc`, …) via `adapter.dispatch`; models use only portable SQL | The same models must build on DuckDB and Databricks |
| 2026-12-16 | dbt in Airflow | Cosmos `DbtTaskGroup`, `dbt ls` rendering, one `dbt build` task per model grouped by folder, multi-parent tests detached into their own tasks, every dbt task in a 1-slot `duckdb_writer` pool; `dbt deps` runs in airflow-init and as the first task | Model-level retries and lineage in the Airflow UI; DuckDB has one writer per file |
| 2026-12-16 | Gold model | Star schema (`dim_team`, `dim_player`, `dim_stage`, `fct_match`, `fct_team_match`, `fct_player_match`, `fct_shot`) + three `ml_xg__*` tables sharing one feature schema (distance, angle, header, situation, assisted) | Dashboards query facts/dims; the xG model trains, tests and scores on identical columns |
| 2026-12-16 | Prod bronze | On Databricks, bronze models are **Delta tables** loaded with `read_files` from the UC volume (`/Volumes/workspace/ucl_bronze/landing`); on DuckDB they stay views | A real lakehouse bronze layer in prod, cheap views locally |
| 2026-12-16 | Two DAGs, one factory | `build_medallion_dag(dag_id, target)` creates `ucl_medallion` (DuckDB, 1-slot pool, publish step) and `ucl_medallion_databricks` (adds `sync_bronze_to_databricks`, 4 tasks at a time) | Same code path for both targets; Free Edition has one small warehouse |
| 2026-12-16 | Parity check | `ucl.checks.target_parity` runs the same aggregates on both engines (`make parity`) | Proves the cross-database macros give identical results |
| 2026-12-16 | Simulator model | Dixon-Coles on **90-minute** scores; team strength = β·(standardised log UEFA coefficient) + residual with ridge penalty λ. λ chosen from {0.5…16} on league MD2-8; knockouts held out. Selected: **λ = 4** | The coefficient prior carries early-season information; shrinkage stops 8 matches over-fitting; extra time is a different game |
| 2026-12-16 | Evaluation design | Walk-forward per round (17 rounds), every model refitted on earlier rounds only; scored with log loss, RPS and Brier against 3 baselines (coefficient only, Dixon-Coles without prior, home/draw/away base rates) | No look-ahead; a held-out window the tuning never touched |
| 2026-12-16 | Monte Carlo | 10,000 sims × 6 snapshots; scores sampled from the full Dixon-Coles grid (keeps the low-score correction); ET = rates/3 then 50/50 penalties; higher league seed hosts the 2nd leg; final at a neutral venue. Knockout snapshots use the real bracket recovered from `fct_knockout_tie`; pre-season uses the UEFA seeding pairs with random draws | Realistic tie mechanics without hand-coding the 2024/25 draw |
| 2026-12-16 | ML outputs → bronze | The simulator writes to bronze source `ml_simulator`; dbt exposes `ml_sim__*` gold tables (tag `ml_output`, built by a second Cosmos group after the ML task). Logged to MLflow experiment `ucl-tournament-simulator` | Model outputs get the same lineage, sync, tests and parity check as any source |
| 2026-12-16 | xG features | Model features = **distance, angle, header, penalty** only, the fields all three sources record reliably. Situation and assisted kept as a StatsBomb-only ablation | ESPN writes situation tags mostly on goals (73% of its tagged direct free kicks are goals vs 7% in StatsBomb), so they'd leak the outcome |
| 2026-12-16 | xG model | Candidates base rate / logistic / **gradient boosting** (`HistGradientBoosting`, monotone in distance and angle, isotonic calibration); selected by 5-fold CV **grouped by match** on StatsBomb. The fitted model is tested on Wyscout and scored on UCL 2024/25. MLflow experiment `ucl-xg-model`; outputs to bronze source `ml_xg` → `ml_xg__*` gold tables | Grouped CV keeps shots from one match on one side; two out-of-provider test sets show whether it transfers |
| 2026-12-16 | StatsBomb ingestion | Stream the ~12 GB of event files one match at a time, keep only shot events in bronze, never store or commit the full events | Licence §1.2.1 forbids redistributing the data; shots are all the xG model needs |
| 2026-12-17 | Dashboards as code | Superset dashboards defined in `superset/dashboards.py` (SQL datasets, charts, layouts, native filters) and written as a Superset import bundle with name-derived UUIDs; `make dashboards` imports it | Dashboards live in git, review like code, and rebuild identically; re-importing overwrites instead of duplicating |
| 2026-12-17 | Serving snapshot | `publish_serving_snapshot` copies gold's reporting tables (not the xG training/test sets) to `ucl_serving.duckdb` via a temp file + atomic rename; DuckDB's HUGEINT sums cast to BIGINT | Implements the serving decision above; served column types match Databricks; third-party training shots stay out of the BI layer |
| 2026-12-17 | CI | GitHub Actions builds the Airflow image and runs pytest (incl. DAG import) and `dbt build` on DuckDB over an **empty bronze layer**; tests asserting season facts are tagged `needs_data` and run only in the pipeline | No provider data may be committed, yet every model and schema test still compiles and executes on each push |
| 2026-12-17 | Cosmos workaround | A `node_converters` entry for tests puts detached (multi-model) tests in a `multi_model_tests` group | Cosmos 1.16 puts them in the last-rendered folder's group (astronomer-cosmos#1469), which made a silver ↔ gold task-group cycle that Airflow 3.5 will refuse to parse |

### Data sources

| Source | Role | Key? | Committed to git? |
|---|---|---|---|
| ESPN site API | Main match data: results, lineups, player/team match stats | No | No, raw JSON is cached locally |
| openfootball | Public-domain fixtures and results: dbt seed and a reference to check ESPN against | No | **Yes** |
| StatsBomb Open Data | xG training data (about 95k shots over 3,961 matches) | No (registration requested by their licence) | No, loaded at run time; attribution + logo in README |
| Wyscout public dataset (2019, CC BY 4.0 per the Scientific Data paper; figshare's API shows no licence field) | Test of how well the xG model transfers to another provider | No | No |
| ~~ClubElo~~ → UEFA club coefficients (Wikipedia) | Pre-season team-strength prior for the simulator | No | **Yes**, with CC BY-SA attribution |
| API-Football (fallback) | Only if ESPN is missing matches | Free key | No |

**Dropped:** Sofascore (blocks automated access; dropped 2026-12-16), FotMob (terms forbid scraping, and it had soccerdata's scraper removed), FBref (xG deleted 2026-01-20), Understat (no UCL coverage), WhoScored (needs CAPTCHA solving, and the data is Opta's), UEFA.com (terms ban scraping), football-data.org and SportMonks (the parts we need are paid).

**What goes in the repo:** code, dbt models, the cross-source ID tables, the openfootball seed, model artefacts and aggregated gold outputs. Raw provider responses stay out (gitignored), and no bot-challenge or CAPTCHA bypass code is shipped.

---

## One-week plan

- [x] **Day 1a:** scaffold the repo, docker compose (Airflow, Superset, MLflow, Postgres), dbt project with DuckDB + Databricks targets
- [x] **Day 1b:** Databricks connection check (`make dbt-prod-debug`) passes
- [x] **Day 1c:** data checks (`python -m ucl.checks.source_checks`): ESPN returns all 189 matches; Sofascore shot map reachable without a challenge; StatsBomb licence read and shots counted; ClubElo ratings for all 36 clubs. Results in the day-1c log
- [x] **Day 2:** bronze ingestion (ESPN, openfootball, StatsBomb shots, UEFA coefficients, Wyscout) as Airflow tasks
- [x] **Day 3:** silver models (typing, deduplication, team crosswalk, reconciliation, three shot sources in one pitch frame) + dbt tests, run from Airflow via Cosmos
- [x] **Day 4:** gold star schema (fct_match, fct_shot, fct_player_match, dims) + Databricks prod target
- [x] **Day 5:** tournament simulator (Dixon-Coles with a UEFA-coefficient prior + Monte Carlo of league phase and knockouts), scored as a match predictor (log loss / RPS vs a coefficient-only baseline)
- [x] **Day 6:** xG model (logistic baseline → calibrated gradient boosting, trained on StatsBomb, tested on Wyscout, tracked in MLflow), then applied to the 4,571 UCL 2024/25 shots with a location from ESPN commentary
- [x] **Day 7:** Superset dashboards, GitHub Actions CI (`dbt build` on DuckDB), README with architecture diagram and screenshots

**Roadmap (after the week):** gradient-boosted match outcome model with SHAP; player similarity and roles (UMAP + GMM/HDBSCAN); full event data if a legitimate source appears.

---

## Log

### 2026-12-16 · Planning and source survey

- Reviewed the GitHub workspace and profile README. The old UCL project is not cloned locally.
- Agreed on the stack, architecture and dashboard (see Decisions).
- Ran a data-source survey covering 17 candidate sources. Full report: [`docs/research/data-source-survey.md`](docs/research/data-source-survey.md); research notes are in [`docs/research/notes/`](docs/research/notes/).
- Main findings:
  - **No openly licensed event-level dataset exists for UCL 2024/25.**
  - FBref removed all advanced stats, including xG, across every season on 2026-01-20.
  - FotMob's terms now forbid scraping.
  - Sofascore has returned bot-challenge 403s since June 2026.
  - The ESPN API was checked first-hand and returns the final with full lineups and stats, but no xG.
- Approved the one-week cut: tournament simulator + xG model.
- Checked the local machine: Docker 29 + Compose running, `gh` logged in, Python 3.12, 30 GB RAM, 16 cores.
- Deleted the old `ucl-data-pipeline` Claude agent file, which targeted the old Kaggle dataset.

### 2026-12-16 · Day 1a: scaffold and local stack

- Created the repo layout: `airflow/`, `dbt/`, `src/ucl/`, `docker/`, `docs/research/`, `notebooks/`, `data/` (gitignored).
- **docker compose** (adapted from the official Airflow 3.4.1 file): Postgres (shared by Airflow and Superset), Airflow api-server, scheduler and dag-processor, Superset, MLflow, plus one-off init services.
- **dbt project** with `dev` (DuckDB) and `prod` (Databricks) targets, both reading secrets from env vars; a `generate_schema_name` macro fixes the medallion schema names.
- **Airflow DAG skeleton** `ucl_medallion`: ingest → transform → ml → publish, all placeholder tasks for now.
- `.env` generated with random local passwords (gitignored); `.env.example` documents every variable. Added a `Makefile` and a `README.md` with an architecture diagram.
- Moved the research report and notes into `docs/research/`.
- **Problems hit and fixed during the build:**
  - The default `apache/superset:6.1.0` image runs Python 3.10, which DuckDB 2.x doesn't support → switched to the official `6.1.0-py312` variant.
  - Installing `databricks-sqlalchemy` 2.x upgraded SQLAlchemy to 2.1 and broke Superset (it runs on 1.4) → pinned `sqlalchemy==1.4.54` + `databricks-sqlalchemy==1.0.5`.
  - `dbt-databricks` 1.13.1 needs `dbt-core<1.12.8` → pinned dbt-core 1.12.7.
  - MLflow 3 rejected calls from the Airflow container ("Invalid Host header") → added `--allowed-hosts` for the container hostnames.
- **Verified:** every service is healthy; the DAG loads with no import errors; Airflow and Superset logins work; a test MLflow run was logged from Airflow; `dbt debug` passes on DuckDB; Superset reads (read-only) a DuckDB file written by Airflow.
- Created the private GitHub repo and pushed the first commit.
- **Databricks connected:** the workspace URL, SQL warehouse HTTP path and token are in `.env`. `make dbt-prod-debug` passes against the Serverless Starter Warehouse, catalog `workspace` (first connection took about 10 s to start the warehouse).

### 2026-12-16 · Day 1c: source checks

Re-runnable script: `src/ucl/checks/source_checks.py` (`docker compose run --rm airflow-cli -c "python -m ucl.checks.source_checks"`). It writes details to `data/cache/checks/source_checks.json`.

| Check | Result | Notes |
|---|---|---|
| ESPN site API | ✅ PASS | **189 matches, 36 teams, 618 goals**, all identical to UEFA's official totals. 144 league phase + 16 playoffs + 16 R16 + 8 QF + 4 SF + 1 final; 2 matches went to extra time and 2 to penalties. Spot-checked 6 match summaries: 11 starters per side, 14 player stats, 28 team stats, key events. Date-range queries return HTTP 400, so ingestion walks the season one day at a time |
| openfootball | ✅ PASS | CC0, all 189 results with half-time scores. Team names differ from ESPN (e.g. "FC Internazionale Milano" vs "Internazionale"), so silver needs a team crosswalk |
| StatsBomb Open Data | ✅ PASS | 80 competition-seasons, **3,961 matches**, ~24 shots/match on a sample → **~95k shots** (~64k men's). Shot fields: location (120×80), end location, body part, technique, type, first time, freeze frame, `statsbomb_xg`. Full events ≈ 12 GB. Repo moved to `hudl/open-data` (old URLs redirect) |
| StatsBomb licence | ✅ read | User Agreement (updated 8 Sep 2023): free for research/analysis; analysis may be shared publicly; **no redistributing or reproducing the data**, **no commercial use**, **StatsBomb logo required** on any published analysis, and users are **asked to register** at statsbomb.com/resource-centre |
| ClubElo | ❌ FAIL | API returns redirects or connection errors; the website is now a JS app with no data feed. Not scraped. Replaced by UEFA coefficients |
| UEFA club coefficients | ✅ PASS | All 36 league-phase clubs have a 2024 coefficient in Wikipedia's seeding table (CC BY-SA) |
| Sofascore | ⏸️ not run | My single test request was blocked by Claude Code's safety check as unauthorised access, and I didn't work around it. The earlier research already saw 403s even on robots.txt |

- Fixed during the run: one ESPN request hit a transient "network unreachable" error inside the container → added retry with exponential backoff (5 retries, also on 429/5xx) to the HTTP session. That will be reused for ingestion.
- Wyscout (figshare) not checked yet; do it at the start of day 2.
- **Decision:** Sofascore dropped (agreed with you). UCL 2024/25 shot-level xG moves to the roadmap.

### 2026-12-16 · Day 2: bronze ingestion

- **Wyscout check:** ✅ events.zip is only 77 MB (matches.zip 0.6 MB), figshare publishes MD5s for every file, citation DOI `10.6084/m9.figshare.c.4415000.v5`.
- **Shared helpers:** `ucl/common/http.py` (one session: project User-Agent, gzip, retry with backoff on connection errors / 429 / 5xx) and `ucl/common/bronze.py` (`BronzePartition`: envelope writer, atomic writes, `_SUCCESS.json` manifests, skip-if-complete).
- **One ingestion module per source** in `src/ucl/ingest/`: `espn`, `openfootball`, `uefa_coefficients`, `statsbomb` (streams each match's events with 8 threads, keeps only shots, resumable per competition-season), `wyscout` (downloads once into `data/cache/`, verifies MD5, reads the zips in memory without extracting).
- **Airflow:** the `ingest_bronze` group now runs the five real tasks in parallel (2 retries each, 2 h timeout for StatsBomb). DAG param `force` re-ingests. Transform / ML / publish are still placeholders.
- **Tests:** `tests/test_ingest_parsers.py`, 8 tests on the openfootball and Wikipedia parsers using small licensed fixtures (`tests/fixtures/`). pytest added to the Airflow image; `make test` runs them.
- **First full run** (`day2_bronze_0519`): ✅ success in **6 min 30 s**, ~36 MB of bronze in total:

| Dataset | Rows | Notes |
|---|---|---|
| espn/scoreboard_events, espn/match_summary | 189 + 189 | 189 distinct event IDs; final has 22 + 23 players in the rosters |
| openfootball/matches (+ raw cl.txt) | 189 | |
| uefa_coefficients/clubs (+ raw wikitext) | 36 | Wikipedia revision `1390241909` pinned |
| statsbomb/competitions, matches, shots | 80 / 3,961 / **101,227** | 66,854 men's + 34,373 women's shots. Mean StatsBomb xG 0.107 vs actual goal rate 0.112, a good sanity check |
| wyscout/competitions, teams, matches, tags, event_names, shots | 7 / 142 / 1,941 / 59 / 36 / **43,078** | Shots: Italy 8,806, England 8,451, France 8,327, Spain 7,979, Germany 6,898, World Cup 1,419, Euro 1,198 |

- **Re-run check:** calling every ingester again returns `skipped` for all five, so re-triggering the DAG costs nothing.
- **Data-quality findings for silver:**
  - ESPN flags 2 matches as decided in extra time without penalties, but openfootball has no `a.e.t.` marker on them (e.g. Inter 4-3 Barcelona, SF 2nd leg).
  - StatsBomb has more shots than estimated (101k vs ~95k) because the women's competitions average more shots per match. The xG training set should filter to men's competitions in silver.

### 2026-12-16 · Day 3: silver layer

- **Fix to day-2 ingestion:** Wyscout stores direct free kicks and penalties under eventName "Free Kick", so the shots-only filter had missed them. Re-ingested from the cached archives: 45,945 shots (43,078 open play + 2,209 free kicks + 658 penalties).
- **dbt groundwork:** `dbt_utils` package; `macros/cross_db.sql` with DuckDB and Databricks versions of every engine-specific function; 12 bronze views (`brz_<source>__<dataset>`) that read the files directly and show only the latest `ingest_date` snapshot.
- **Silver models (13 + 1 seed):**

| Model | Rows | What it is |
|---|---|---|
| `slv_espn__matches` | 189 | stage, leg, scores, decided_by (regular / extra time / penalties), shoot-out score, venue, attendance |
| `slv_espn__teams` | 36 | |
| `slv_espn__lineups` | 8,223 | every squad member per match: starter, subbed in/out, position, formation place |
| `slv_espn__player_match_stats` | 8,223 | 14 counting stats pivoted to columns |
| `slv_espn__team_match_stats` | 378 | 23 box-score stats (possession, passes, tackles, …) |
| `slv_espn__shots` | 4,758 | shots parsed from commentary (see decision above) |
| `slv_openfootball__matches`, `slv_uefa__club_coefficients` | 189 / 36 | typed reference data |
| `team_crosswalk` (seed) → `slv_teams` | 36 | conformed teams with every source's ID + coefficient + pot |
| `slv_matches` | 189 | conformed matches with team keys, reconciled against openfootball |
| `slv_statsbomb__shots` | 101,227 | xG training shots, with competition / gender context |
| `slv_wyscout__shots` | 45,945 | xG transfer-test shots, Wyscout tags decoded |

- **Findings while building:**
  - **ESPN commentary has every shot with coordinates.** Final: 31 commentary shots vs 23 + 8 in the box score. Season: 4,758 shots in 188 matches; match 733149 (5 Mar 2025, Feyenoord vs Inter) has no commentary at all. 171 shots (3.6%) have no location recorded (0, 0) → null + `has_location` flag.
  - ESPN's `fieldPositionX` is a share of **half** the pitch: penalties average 0.227 (≈ 11.9 m), and the "six yard box" / "outside the box" wording agrees.
  - 6 StatsBomb shots taken directly from corners are logged just past the goal line → clamped to the pitch.
  - Reconciliation: **189/189 ESPN matches found in openfootball, 189/189 scores agree**; the extra-time flag disagrees for 2 (PSV-Juventus, Inter-Barcelona), where openfootball omits the marker. That's a known source gap, so the test warns and only errors above 2.
  - StatsBomb sanity: men's shots average xG 0.102 vs goal rate 0.109.
- **Tests: 107 pass + 1 expected warning** (83 schema tests + 3 singular tests: UEFA totals 189 / 618 / 36, ESPN shot coverage ≥ 95%, all three sources' penalties within 2 m of the 94 m spot).
- **Airflow + Cosmos:** the DAG now has 44 tasks: ingestion → `dbt_deps` → `dbt_silver` (25 build tasks grouped bronze / silver/espn / silver/reference / silver/xg_training / silver/conformed, plus 9 cross-model test tasks) → gold / ML / publish placeholders. Run `day3_silver_0544`: **44/44 success in 3 min 24 s** (ingestion skipped, bronze already complete).

### 2026-12-16 · Day 4: gold layer and Databricks

- **Gold models (10):** `dim_team` (36), `dim_player` (1,106), `dim_stage` (6), `fct_match` (189), `fct_team_match` (378), `fct_player_match` (8,223), `fct_shot` (4,758), `ml_xg__train_statsbomb` (66,578 men's shots), `ml_xg__test_wyscout` (45,869), `ml_xg__score_ucl` (4,571 UCL shots with location).
- **Shot geometry macro** (`macros/shot_geometry.sql`): distance to goal centre and the angle the goal mouth subtends (atan2 form), in the shared 105 × 68 m frame.
- **Shooter resolution:** every commentary shooter name matches a squad player, but Shakhtar has **two players called "Pedrinho"**. `fct_shot` keeps only on-pitch candidates and flags the rest as ambiguous; a test requires ≥ 99% resolved.
- **Gold tests:** 73 pass on DuckDB, including a known-truth test: 144 league-phase matches, 618 goals, **Liverpool top on 21 points**.
- **Databricks:**
  - `ucl.common.databricks_sync` creates `workspace.ucl_bronze` + managed volume `landing` and mirrors `data/bronze/`: **121 files, 36.2 MB**; re-runs skip unchanged files.
  - First `dbt build --target prod`: 108 of 178 passed straight away; **one dialect gap**: Spark can't cast ESPN's minute-precision `2024-09-17T16:45Z` → Databricks `iso_to_utc` now parses with an explicit pattern and pins UTC.
  - Full prod build: **177 pass + 1 expected warning** in 72 s.
  - **Parity DuckDB vs Databricks: 26/26 identical** (row counts, 618 goals, 8,372,857 attendance, xG and distance sums, first kick-off).
- **Airflow:** DAG factory → `ucl_medallion` + `ucl_medallion_databricks`, 64 tasks each (the dbt group now covers seeds + bronze + silver + gold + tests).
  - `ucl_medallion` run `day4_0600`: **64/64 success in 5 min 16 s**.
  - `ucl_medallion_databricks` run `day4_0600` **failed** at `sync_bronze_to_databricks`: on a re-run, Unity Catalog answers "schema already exists" with a plain `BadRequest`, not `ResourceAlreadyExists`. **Fix:** look up the schema/volume before creating. Re-run `day4_dbx_retry`: **64/64 success in 3 min 42 s**.
- **Makefile:** `TARGET=dev|prod` for dbt commands, plus `trigger-databricks`, `sync-bronze`, `parity`, `source-checks`.

### 2026-12-16 · Day 5: tournament simulator

- **Data for the model:**
  - `slv_espn__linescores`: goals per period from ESPN's match header (all 189), giving exact **half-time and 90-minute scores**. This also settles the openfootball extra-time gap at the source (e.g. PSV-Juventus 2-1 after 90', 3-1 a.e.t.). New test: line scores add up to the final score.
  - `fct_match` gains `round_name`, `round_key` (17 walk-forward rounds), 90-minute scores and `result_90`.
  - New `fct_knockout_tie` (23 ties: 8/8/4/2/1) with aggregate and winner. ESPN sets `advance` only when there is a next round, so the **final's winner came out null** → winner falls back to aggregate, then the shoot-out. Test: complete bracket, 2 legs per tie, PSG champions.
- **Code:** `ucl/ml/dixon_coles.py` (model), `ucl/ml/simulator.py` (walk-forward, Monte Carlo, MLflow, bronze output), `ucl/common/warehouse.py` (reads gold from DuckDB or Databricks). 6 new unit tests (14 total): parameter recovery on synthetic data, probabilities, scoring rules, tie mechanics.
- **Evaluation** (lower is better):

| Model | League MD2-8 log loss (tuning, 126) | Knockout log loss (hold-out, 45) | Knockout RPS |
|---|---|---|---|
| **DC + coefficient prior, λ = 4 (selected)** | **0.889** | **1.042** | **0.228** |
| DC without prior | 0.945 | 1.059 | 0.229 |
| Coefficient only | 0.940 | 1.062 | 0.241 |
| Base rates | 0.965 | 1.090 | 0.247 |

  The selected model beats every baseline on the hold-out it never saw (λ = 8 is marginally better there: 1.040). Knockouts are harder for every model (closer teams, more draws). A dbt test now fails if the selected model ever loses to the base-rate baseline.
- **Monte Carlo (10,000 sims per snapshot): PSG's title probability:** pre-season **8.2%** (favourites: Man City 14.9%, Bayern 14.4%, Real Madrid 13.3%) → after league phase **2.1%** (15th, into the play-offs, Liverpool next in the real bracket) → before R16 **8.9%** (Liverpool favourites at 19.2%) → before QF **16.6%** → before SF **17.2%** → before final **53.8%**. Every snapshot sums to exactly 16 / 8 / 4 / 2 / 1 teams per round (dbt test).
- **Pipelines:** ML task + `dbt_ml_outputs` group added to both DAGs (78 / 79 tasks). Run `day5_sim`: DuckDB **success in 9 min 40 s**, Databricks **success in 7 min 52 s**.
- **Bugs found by the parity check (and fixed):**
  1. PSG's title odds differed slightly between engines (1.061 vs 1.058 summed over snapshots): `fct_knockout_tie` was read **without ORDER BY**, so the two engines returned rows in different orders and the same seed consumed random draws differently. → explicit ordering; parity back to 0 mismatches (now 34 checks incl. simulator outputs).
  2. The bronze sync compared **file size only**, so a regenerated same-size file (the re-run evaluation output) was silently skipped. → also compare modification time.
- **Final verification after the fixes** (run `day5_final`): DuckDB **78/78 in 10 min 0 s**, Databricks **79/79 in 7 min 23 s**, parity **34/34 identical**.
- **Known simplifications** (documented in the code): shoot-outs are 50/50; the pre-season run borrows the 5 global parameters (scoring level, home advantage, ρ, coefficient effects) from the league-phase fit; league tiebreakers are points → GD → GF → lots; both DAGs write simulator output to the same local bronze partition (results are identical by design).

### 2026-12-16 · Day 6: xG model

- **Two data problems found before modelling, both fixed:**
  1. **ESPN situation tags leak the outcome.** Of the shots ESPN tags "from a direct free kick", 11 of 15 are goals (73%; StatsBomb: 7%); "fast break" 41% (StatsBomb 16%), "set piece" 21% (10%). The commentary writes the situation mostly when the shot is a goal, so a model using it would read the result off the label. → The model uses only **distance, angle, header and penalty**; header and penalty come from the play type, and all 70 `Goal - Header` plays are tagged as headers.
  2. **ESPN coordinates are Opta's, and Opta's grid isn't in metres.** The first scoring run gave UCL 2024/25 **468 xG for 587 goals (0.80)**. ESPN's data shows Opta's landmarks exactly: every penalty at x = 88.5, "outside the box" stops at 83, "centre of the box" at 94.2, "left side of the six yard box" between y = 37 and 45. A straight rescale put penalties 11.9 m out and made the goal 6.5 m wide. → `macros/pitch_frame.sql` maps each provider's landmarks (from mplsoccer's `opta_dims` / `wyscout_dims` / `statsbomb_dims`) onto the real pitch, piecewise-linearly, for all three sources. UCL 2024/25 now sums to **574.5 xG for 587 goals (0.98)**. The pitch-frame test is tightened from 2 m to 1 m.
- **Also:** `match_id` added to the three feature tables (for grouped cross-validation); `ucl/ml/outputs.py` now holds the bronze writer both models share; the bronze ML folder is renamed `bronze/ml`, because Cosmos groups tasks by the folder's last name and `ml_outputs` existed in bronze and gold.
- **Evaluation** (log loss, lower is better; xG ÷ goals should be ≈ 1):

| Set | Model | Shots | Log loss | AUC | ECE | xG ÷ goals |
|---|---|---|---|---|---|---|
| StatsBomb, 5-fold CV by match | base rate | 66,578 | 0.3305 | 0.531 | 0.005 | 1.00 |
| | logistic | | 0.2837 | 0.786 | 0.008 | 1.00 |
| | **gbm (selected)** | | **0.2828** | **0.787** | **0.001** | **1.00** |
| | gbm + situation + assisted (ablation) | | 0.2798 | 0.794 | 0.002 | 1.00 |
| | StatsBomb's own xG | | 0.2642 | 0.823 | 0.010 | 0.94 |
| Wyscout 2017/18 (transfer) | logistic | 45,869 | 0.2868 | 0.785 | 0.009 | 0.92 |
| | gbm | | 0.2881 | 0.785 | 0.010 | 0.91 |
| UCL 2024/25 (ESPN) | base rate | 4,571 | 0.3704 | 0.541 | 0.017 | 0.87 |
| | gbm | | 0.3110 | 0.786 | 0.016 | 0.98 |

  - Location + header + penalty gets most of the way: situation and assist add only 0.003 log loss. StatsBomb's own xG is better (0.264), since it also sees the goalkeeper and defenders (freeze frames), which no other source here has.
  - **Ranking transfers** to both other providers (AUC 0.785–0.786, same as in-domain). The **level** is 8–9% low on Wyscout, most likely provider-specific shot locations; on UCL 2024/25 it's within 2%.
  - UCL 2024/25 converted 12.8% of shots vs 10.9% in the training data, and the model explains most of that by where the shots were taken (base rate 0.87 → model 0.98).
- **Gold:** `ml_xg__shot_predictions` (every UCL shot with xG), `ml_xg__team_match` (xG for/against), `ml_xg__player_season` (goals vs xG), `ml_xg__evaluation`, `ml_xg__calibration` (reliability curves), `ml_xg__pitch_grid` (xG map, 1 m cells, foot and header). New test `assert_xg_model_quality`: the selected model beats the base rate and its total xG is within 15% of goals on every set (the 0.80 bug would have failed it).
  - Three matches have no xG: Feyenoord v Inter (no commentary), PSV v Brest and Shakhtar v Bayern (2024-12-10, shots logged without locations). Flagged with `has_shot_data`, xG null rather than 0.
  - Raphinha: 13 non-penalty goals from 5.0 non-penalty xG, the biggest overperformance of the season. The final: PSG 2.4 xG, Inter 0.7.
- **Code:** `ucl/ml/xg_model.py`, 8 new unit tests (22 total): portable features, out-of-fold models beat the base rate and are calibrated in total, monotone in distance, clipped probabilities, calibration bins, xG map, JSON-safe output records.
- **Pipelines:** `xg_model` task replaces the placeholder in both DAGs (90 / 91 tasks). Run `day6_xg`: both green, but parity **2 mismatches** in `ml_xg__evaluation` (cross-validated log loss 3.341 vs 3.340, AUC 7.944 vs 7.948), with every shot's xG identical.
- **Bug found by the parity check (and fixed):** `read_sql` on Databricks guessed column types from the values, so StatsBomb's `match_id` (a STRING of digits) came back as integers there and as text from DuckDB. `GroupKFold` orders the groups, so the two targets built **different cross-validation folds**. → Columns are now converted by the SQL type the API reports (numbers, booleans; strings stay strings). New unit test with a fake Databricks client.
- **Final verification** (run `day6_final`): DuckDB **90/90 in 10 min 8 s**, Databricks **91/91 in 9 min 9 s**, parity **46/46 identical** across 18 tables, including both models' outputs.

### 2026-12-17 · Day 7: dashboards, CI, README

- **Serving snapshot** (`ucl/serving/snapshot.py`, replaces the placeholder task): copies the 18 reporting tables of gold into `data/warehouse/ucl_serving.duckdb` through a temp file and an atomic rename, with a `serving_meta.snapshot_info` row (publish time, row counts). The xG training and test sets stay out. Superset reads it through a read-only mount; the task takes about 1 s. 3 unit tests.
- **Dashboards as code** (`superset/dashboards.py`, `make dashboards`): 13 SQL datasets over the snapshot, 24 charts, 3 dashboards, written as a Superset import bundle with name-derived UUIDs.
  - **Season overview:** totals, league-phase table with UEFA tie-breakers, goals per match by stage, top scorers, knockout ties.
  - **Tournament simulator:** title chances through the season, stage odds and attack / defence ratings at a chosen snapshot (native filter), pre-match probabilities vs results, walk-forward evaluation.
  - **Expected goals:** totals, model xG surface (heatmap), shot map and match table by team (native filter, default PSG), xG for / against per team, players' goals minus xG, calibration, model scores. Carries the StatsBomb logo and the Wyscout citation.
  - Every chart's query was first run against the snapshot (189 matches, 618 goals, Liverpool 21 pts, 574.5 xG for 587 goals), then each dashboard was checked in the browser. Fixes from that pass: readable column labels, shorter axis labels, distinct team colours, equal-size calibration points, a "5+ goals" filter instead of a row limit.
  - **Bug in the import step:** `superset import-dashboards` updated the dashboards but silently kept the old charts and datasets. Switched to `superset import-directory --overwrite`.
  - Screenshots in `docs/img/` come from Superset's own "Download as image".
- **CI** (`.github/workflows/ci.yml` → `ci/checks.sh`, also `make ci`): builds the Airflow image, then inside it, with only the code copied in (no `.env`, no data): `dbt deps`, a throwaway SQLite Airflow DB, pytest (30 tests), and `dbt build` on DuckDB over an **empty bronze layer** (`ucl.checks.empty_bronze` writes one empty file per bronze dataset the models read). 222 nodes pass. The 15 tests that assert facts about the season are tagged `needs_data` and run only in the pipeline. Locally: 1 min 52 s.
- **New DAG tests** (`tests/test_dags.py`): both DAGs import, keep their shape, and have no task-group cycles.
- **Bug found by those tests: silver ↔ gold task-group cycle.** Cosmos 1.16 puts every detached (multi-model) test in the folder group of whichever node it rendered last ([astronomer-cosmos#1469](https://github.com/astronomer/astronomer-cosmos/issues/1469), still open), so gold's relationship tests sat inside `dbt.models.silver`. Airflow 3.4 only warns; 3.5 refuses to parse. → A `node_converters` entry for tests rebuilds them, with Cosmos's own helpers, in a `multi_model_tests` group (24 tests). Same task counts (90 / 91). Also removed two deprecated Cosmos arguments.
- **Cold-start parse time:** from a cold start the DAG file runs `dbt ls` six times while parsing, more than Airflow's default 30 s import timeout in a fresh container; CI raises it. The running stack is unaffected (Cosmos caches the result).
- **README:** CI badge, architecture diagram with the serving snapshot, quickstart through to the dashboards, Dashboards and Tests sections with screenshots, StatsBomb logo, ESPN attribution.
- **Final verification** (run `day7_final`): DuckDB **90/90 in 19 min 35 s**. Longer than day 6 only because the UTC date changed, so every source was re-ingested into a new `ingest_date` partition (StatsBomb 7 min 17 s, ESPN 4 min 20 s); dbt and ML times unchanged. Databricks **91/91 in 10 min 29 s**. Parity **46/46 identical**, on data re-ingested from every source today.

### 2026-12-17 · Wrap-up: findings, class report, going public

- **Findings** from the gold layer, now in the README under "Key findings":
  - PSG finished 15th on points but 7th on xG difference in the league phase.
  - Draws: 12.5% of league-phase matches against 19.6% predicted, so the model over-predicts draws in the new format.
  - Coefficient rank vs league rank correlates at 0.52 (Spearman).
  - League-phase xG difference correlates at 0.86 with goal difference.
  - Bayern had the best xG difference (+19.9) but scored 7.3 goals below their xG.
  - Raphinha scored 8.0 goals above his xG.
- **Clearest next improvement:** fit the simulator's strengths on xG as well as goals. The goals-only fit under-rated PSG after the league phase.
- **Class report** (`report/`, gitignored):
  - LaTeX, 33 pages, built with `latexmk -pdf main.tex`.
  - Sections: data sources and licensing, architecture (TikZ diagram), pipeline, both models (with pgfplots charts of title odds and calibration), dashboards, testing and CI, findings, limitations.
  - Screenshots:
    - MLflow: captured with headless Chrome. The experiments were tagged `mlflow.experimentKind=custom_model_development` so the UI opens in its model-training view.
    - Airflow and Databricks: captured in a visible Chrome window after you signed in.
    - A screenshot that is missing shows as a placeholder box, so the report always compiles.
- **Before going public:** scanned the whole git history for `.env` files, tokens, keys and raw data. Nothing was found; the largest files are the three dashboard images.
- **Repo made public; `ucl-player-analytics` archived** (both on your go-ahead). The profile README now links this repo instead of the archived one.
- **Report redesign:**
  - White cover with the UEMF and EIDIA logos.
  - Fonts: Pagella body, sans-serif headings.
  - Shaded table headers and callout boxes for the findings.
  - LuaLaTeX can't load system fonts here (`luaotfload` isn't installed), so the build stays on pdfLaTeX.
- **Screenshot capture bug:** the first two Airflow/Databricks capture attempts missed your sign-in. The script used `time.sleep` between checks, which stops Playwright from processing browser events, so it kept reading the tabs' original URLs. It now waits with Playwright's own `wait_for_timeout`.
  - Dropped two Databricks shots: sample rows (they need a running SQL warehouse) and lineage (covered by a tooltip).

---

## Open questions and risks

- **StatsBomb registration:** the licence asks users to register (name + email) at statsbomb.com/resource-centre. Only you can do that.
- **Coefficient prior is a 5-year measure:** it underrates newly strong clubs (e.g. Brest) and overrates fading ones. The simulator shrinks toward it rather than fixing it, and the evaluation will show how much it matters.
- **ESPN commentary is unofficial and text-based:** a template change would break the parsing. The accepted-values tests on body part / situation / outcome and the coverage test would catch it. Its situation tags are outcome-dependent (day 6), so they're displayed but never used as model features.
- **xG level on Wyscout is 8–9% low:** ranking transfers, the level doesn't fully. Likely provider-specific shot locations; not investigated further this week.
- **Cosmos workaround:** the `multi_model_tests` converter relies on Cosmos internals (`create_test_task_metadata`, `create_airflow_task`). Drop it once astronomer-cosmos#1469 is fixed; `test_no_task_group_cycles` will catch a regression either way.
- **Databricks Free Edition limits:** serverless-only compute with usage quotas; check that dbt runs fit before relying on it daily.
