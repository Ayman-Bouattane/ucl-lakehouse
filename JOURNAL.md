# Design log: UCL 2024/25 lakehouse

What was decided, built and learned, grouped by topic: the design decisions and why they were made, the numbers each layer produces, and the bugs found along the way.
The project replaces the archived [`ucl-player-analytics`](https://github.com/Ayman-Bouattane/ucl-player-analytics) (SQLite ETL + K-Means + dashboard).

**Status:** complete. Both pipelines pass end to end (DuckDB 90/90 tasks, Databricks 91/91), the two engines agree on 46/46 parity checks, and CI is green.
**Roadmap:** fit the simulator's strengths on xG as well as goals; a gradient-boosted match outcome model with SHAP; player similarity and roles (UMAP + GMM/HDBSCAN); full event data if a legitimately licensed source appears.

---

## Contents

1. [Scope](#scope)
2. [Data sources](#data-sources)
3. [Platform decisions](#platform-decisions)
4. [Bronze: ingestion](#bronze-ingestion)
5. [Silver: cleaning and conforming](#silver-cleaning-and-conforming)
6. [Gold: star schema and features](#gold-star-schema-and-features)
7. [Production on Databricks and parity](#production-on-databricks-and-parity)
8. [Tournament simulator](#tournament-simulator)
9. [xG model](#xg-model)
10. [Serving and dashboards](#serving-and-dashboards)
11. [Testing and CI](#testing-and-ci)
12. [Bugs found and fixed](#bugs-found-and-fixed)
13. [Findings](#findings)
14. [Open questions and risks](#open-questions-and-risks)

---

## Scope

- **Season:** UCL 2024/25 (PSG 5-0 Inter, 31 May 2025): the most recent full season and the first with the 36-team league phase.
- **Models:** a **tournament simulator** (Dixon-Coles with a UEFA-coefficient prior + Monte Carlo, also scored as a match predictor) and an **xG model** (trained on StatsBomb, tested on Wyscout, applied to UCL 2024/25). Both fit what the open data actually supports.
- **Platform:** medallion lakehouse, Airflow orchestration, dbt on two engines (DuckDB and Databricks), MLflow tracking, Superset dashboards.

---

## Data sources

A survey of 17 candidate sources is in [`docs/research/data-source-survey.md`](docs/research/data-source-survey.md) (notes in [`docs/research/notes/`](docs/research/notes/)). Main conclusions:

- **No openly licensed event-level dataset exists for UCL 2024/25.**
- FBref removed all advanced stats, including xG; FotMob's terms forbid scraping; Sofascore returns bot-challenge 403s.
- ESPN's public site API returns every match with line-ups, box scores and commentary, but no xG.

| Source | Role | Key? | Committed to git? |
|---|---|---|---|
| ESPN site API | Main match data: results, line-ups, player/team match stats, commentary (shots with location) | No | No, raw JSON is cached locally |
| openfootball | Public-domain fixtures and results: dbt seed and a reference to check ESPN against | No | **Yes** (CC0) |
| StatsBomb Open Data | xG training data (101,227 shots over 3,961 matches; 66,578 men's shots used) | No (their licence asks users to register) | No, loaded at run time; attribution + logo in README and dashboards |
| Wyscout public dataset (Pappalardo et al. 2019, CC BY 4.0) | Test of how well the xG model transfers to another provider | No | No |
| UEFA club coefficients (Wikipedia, CC BY-SA) | Pre-season team-strength prior for the simulator | No | **Yes**, with attribution; revision `1390241909` pinned |

**Dropped:** ClubElo (API unreachable, the site is now a JS app; replaced by UEFA coefficients), Sofascore (blocks automated access), FotMob (terms forbid scraping), FBref (xG removed), Understat (no UCL coverage), WhoScored (needs CAPTCHA solving, and the data is Opta's), UEFA.com (terms ban scraping), football-data.org and SportMonks (the parts needed are paid). API-Football (free key) stays a fallback only if ESPN ever misses matches.

**What goes in the repo:** code, dbt models, the cross-source ID tables, the openfootball seed, model artefacts and aggregated gold outputs. Raw provider responses stay out (gitignored), and no bot-challenge or CAPTCHA bypass code is shipped.

### Source checks (`python -m ucl.checks.source_checks`)

| Check | Result | Notes |
|---|---|---|
| ESPN site API | ✅ | **189 matches, 36 teams, 618 goals**, identical to UEFA's official totals: 144 league phase + 16 play-offs + 16 R16 + 8 QF + 4 SF + 1 final; 2 matches went to extra time and 2 to penalties. Date-range queries return HTTP 400, so ingestion walks the season one day at a time |
| openfootball | ✅ | CC0, all 189 results with half-time scores. Team names differ from ESPN ("FC Internazionale Milano" vs "Internazionale"), so silver needs a crosswalk |
| StatsBomb Open Data | ✅ | 80 competition-seasons, 3,961 matches. Shot fields: location (120×80), body part, technique, type, freeze frame, `statsbomb_xg`. Full events ≈ 12 GB |
| StatsBomb licence | ✅ read | Free for research and analysis; analysis may be shared; **no redistributing the data**, **no commercial use**, **StatsBomb logo required** on published analysis, users **asked to register** |
| UEFA club coefficients | ✅ | All 36 league-phase clubs have a 2024 coefficient in Wikipedia's seeding table |
| Wyscout (figshare) | ✅ | events.zip is 77 MB; figshare publishes an MD5 for every file; DOI `10.6084/m9.figshare.c.4415000.v5` |
| ClubElo | ❌ | Redirects / connection errors; not scraped |

---

## Platform decisions

| Area | Decision | Why |
|---|---|---|
| Architecture | Medallion lakehouse: bronze (raw, append-only) → silver (typed, deduplicated, matched across sources) → gold (star schema + ML outputs) | Standard pattern for an end-to-end, rebuildable platform |
| Orchestration | Apache Airflow 3 (docker compose, LocalExecutor); dbt models rendered as Airflow tasks with astronomer-cosmos | One task per model, with lineage and model-level retries |
| Transforms | dbt with two targets: **DuckDB** (dev + CI) and **Databricks Free Edition** (prod); dialect gaps bridged with cross-database macros | Fast and free locally, a real cloud lakehouse in prod |
| Cross-database dbt | Engine-specific SQL lives only in `macros/cross_db.sql` (`bronze_files`, `json_str`, `json_unnest`, `iso_to_utc`, …) via `adapter.dispatch`; models use only portable SQL | The same models must build on both engines |
| Bronze storage | Local files under `data/bronze/` in dev; a Unity Catalog volume in prod. No MinIO/S3 container | Keeps the local stack lean (5 long-running containers) |
| dbt layout | dbt runs from its own virtualenv in the Airflow image; schemas fixed to `ucl_bronze` / `ucl_silver` / `ucl_gold` on both targets | Keeps dbt and Airflow dependencies apart; same names in dev and prod |
| dbt in Airflow | Cosmos `DbtTaskGroup`, `dbt ls` rendering, one `dbt build` task per model grouped by folder, multi-model tests detached into their own tasks, every dbt task in a 1-slot `duckdb_writer` pool on dev | Lineage in the Airflow UI; DuckDB allows one writer per file |
| Two DAGs, one factory | `build_medallion_dag(dag_id, target)` creates `ucl_medallion` (DuckDB, publishes the serving snapshot) and `ucl_medallion_databricks` (adds `sync_bronze_to_databricks` and `sync_ml_outputs_to_databricks`, 4 tasks at a time) | Same code path for both targets; Free Edition has one small warehouse |
| ML outputs → bronze | Models write to bronze sources `ml_simulator` and `ml_xg`; dbt exposes them as `ml_sim__*` / `ml_xg__*` gold tables (tag `ml_output`, a second Cosmos group after the ML tasks) | Model outputs get the same lineage, sync, tests and parity check as any source |
| ML tracking | MLflow experiments `ucl-tournament-simulator` and `ucl-xg-model` | Parameters, metrics and runs for every pipeline execution |
| Dashboard | **Apache Superset** reading a read-only serving snapshot; ML outputs precomputed into gold | A full BI platform; models run in Airflow, not in the BI tool |
| Versions | Airflow 3.4.1, Superset 6.1.0 (py312 image), MLflow 3.18.1, Postgres 17, dbt-core 1.12.7 + dbt-duckdb 1.12.0 + dbt-databricks 1.13.1, DuckDB 2.0.1, Cosmos 1.16.0 | Latest stable releases; dbt-core is capped below 1.12.8 by dbt-databricks |

### Build notes

- The default `apache/superset:6.1.0` image runs Python 3.10, which DuckDB 2.x doesn't support → the official `6.1.0-py312` variant.
- Installing `databricks-sqlalchemy` 2.x upgraded SQLAlchemy to 2.1 and broke Superset (it runs on 1.4) → pinned `sqlalchemy==1.4.54` + `databricks-sqlalchemy==1.0.5`.
- MLflow 3 rejected calls from the Airflow container ("Invalid Host header") → `--allowed-hosts` for the container hostnames.
- The first Databricks connection takes about 10 s while the serverless warehouse starts.

---

## Bronze: ingestion

- **Format:** gzipped JSONL per `source/dataset/ingest_date=`; each line is an envelope (`_source`, `_dataset`, `_source_url`, `_ingested_at`) around the untouched `payload`. Atomic writes + a `_SUCCESS.json` manifest; re-runs skip complete partitions (`force` param to override). Silver can always be rebuilt from bronze, and both DuckDB `read_json` and Databricks `read_files` read it.
- **Contracts:** each ingester raises if its source breaks its contract (ESPN ≠ 189 matches or missing line-ups, openfootball ≠ 189, coefficients ≠ 36 across 4 pots, Wyscout ≠ 7 competitions or MD5 mismatch).
- **Text sources:** openfootball (Football.TXT) and Wikipedia (wikitext) are parsed in Python at ingestion, with the raw file kept next to the parsed records.
- **Shared helpers:** `ucl/common/http.py` (one session: project User-Agent, gzip, retry with exponential backoff on connection errors / 429 / 5xx) and `ucl/common/bronze.py` (`BronzePartition`).
- **StatsBomb:** the ~12 GB of event files are streamed one match at a time (8 threads), only shot events are kept, and the full events are never stored or committed (licence §1.2.1).
- **Wyscout:** downloaded once into `data/cache/`, MD5-verified, read from the zips in memory. Direct free kicks and penalties sit under eventName "Free Kick", so the shot filter covers both.

| Dataset | Rows |
|---|---|
| espn/scoreboard_events, espn/match_summary | 189 + 189 |
| openfootball/matches (+ raw cl.txt) | 189 |
| uefa_coefficients/clubs (+ raw wikitext) | 36 |
| statsbomb/competitions, matches, shots | 80 / 3,961 / 101,227 (66,854 men's) |
| wyscout/competitions, teams, matches, tags, event_names, shots | 7 / 142 / 1,941 / 59 / 36 / 45,945 |

Total bronze: about 36 MB. Mean StatsBomb xG 0.107 against an actual goal rate of 0.112, a good sanity check.

---

## Silver: cleaning and conforming

| Model | Rows | What it is |
|---|---|---|
| `slv_espn__matches` | 189 | stage, leg, scores, decided_by (regular / extra time / penalties), shoot-out score, venue, attendance |
| `slv_espn__linescores` | 189 | goals per period: exact half-time and 90-minute scores |
| `slv_espn__teams` | 36 | |
| `slv_espn__lineups` | 8,223 | every squad member per match: starter, subbed in/out, position |
| `slv_espn__player_match_stats` | 8,223 | 14 counting stats pivoted to columns |
| `slv_espn__team_match_stats` | 378 | 23 box-score stats (possession, passes, tackles, …) |
| `slv_espn__shots` | 4,758 | shots parsed from match commentary |
| `slv_openfootball__matches`, `slv_uefa__club_coefficients` | 189 / 36 | typed reference data |
| `team_crosswalk` (seed) → `slv_teams` | 36 | conformed teams with every source's ID + coefficient + pot |
| `slv_matches` | 189 | conformed matches, reconciled against openfootball |
| `slv_statsbomb__shots` | 101,227 | xG training shots with competition / gender context |
| `slv_wyscout__shots` | 45,945 | xG transfer-test shots, Wyscout tags decoded |

- **Team crosswalk:** a hand-checked seed maps our `team_key` to ESPN's id, openfootball's name and Wikipedia's name, with our own unique `team_code` (ESPN gives Benfica and Slovan Bratislava the same abbreviation, SLB).
- **Reconciliation:** 189/189 ESPN matches found in openfootball, 189/189 scores agree. The extra-time flag disagrees for PSV-Juventus and Inter-Barcelona (openfootball omits the marker); ESPN's line scores settle it at the source.
- **Shots from commentary:** ESPN's commentary logs every shot with coordinates and a fixed template (body part, situation, assist type): 4,758 shots in 188/189 matches, 95.9% of box-score shots. Feyenoord v Inter has no commentary; 171 shots (3.6%) have no location and are flagged with `has_location`. ESPN's `fieldPositionX` is a share of **half** the pitch.
- **Shared pitch frame:** every shot source is mapped to one 105 × 68 m frame, attacked goal at x = 105, by a **piecewise-linear mapping between pitch landmarks** (goal line, six-yard line, penalty spot, box edge, halfway; posts, six-yard and box sides) per provider, in `macros/pitch_frame.sql`. A test checks that penalties from all three sources land within 1 m of the spot.
- 6 StatsBomb shots taken directly from corners are logged just past the goal line and are clamped to the pitch.

---

## Gold: star schema and features

| Table | Rows |
|---|---|
| `dim_team`, `dim_player`, `dim_stage` | 36 / 1,106 / 6 |
| `fct_match` (scores, half-time and 90-minute scores, round, ET / penalties, venue, attendance) | 189 |
| `fct_team_match`, `fct_player_match` | 378 / 8,223 |
| `fct_shot` (player, situation, body part, outcome, x / y, distance, angle) | 4,758 |
| `fct_knockout_tie` (aggregate and winner) | 23 |
| `ml_xg__train_statsbomb` / `ml_xg__test_wyscout` / `ml_xg__score_ucl` (one shared feature schema) | 66,578 / 45,869 / 4,571 |

- **Shot geometry** (`macros/shot_geometry.sql`): distance to the goal centre and the angle the goal mouth subtends.
- **Shooter resolution:** every commentary name matches a squad player, but Shakhtar has two players called "Pedrinho". `fct_shot` keeps on-pitch candidates only and flags the rest as ambiguous; a test requires ≥ 99% resolved.
- **Known truths tested:** 144 league-phase matches, 618 goals, Liverpool top on 21 points, a complete bracket with PSG champions.

---

## Production on Databricks and parity

- `ucl.common.databricks_sync` creates `workspace.ucl_bronze` and the managed volume `landing`, then mirrors `data/bronze/` (121 files, 36 MB), skipping unchanged files.
- On Databricks, bronze models are **Delta tables** loaded with `read_files` from `/Volumes/workspace/ucl_bronze/landing`; on DuckDB they stay views.
- **One dialect gap:** Spark can't cast ESPN's minute-precision timestamps (`2024-09-17T16:45Z`), so the Databricks `iso_to_utc` parses with an explicit pattern and pins UTC.
- **Parity** (`make parity`, `ucl.checks.target_parity`): the same aggregates on both engines (row counts, goals, attendance 8,372,857, shot distances, both models' outputs). Result: **46/46 identical** across 18 tables.

---

## Tournament simulator

- **Model:** Dixon-Coles on **90-minute** scores; team strength = β·(standardised log UEFA coefficient) + a residual with ridge penalty λ. λ is chosen from {0.5…16} on league matchdays 2-8 and the knockouts are held out. Selected: **λ = 4**. The prior carries early-season information, shrinkage stops 8 matches from over-fitting, and extra time is a different game.
- **Evaluation:** walk-forward per round (17 rounds), every model refitted on earlier rounds only, scored with log loss, RPS and Brier against three baselines.

| Model | League MD2-8 log loss (tuning, 126) | Knockout log loss (hold-out, 45) | Knockout RPS |
|---|---|---|---|
| **DC + coefficient prior, λ = 4 (selected)** | **0.889** | **1.042** | **0.228** |
| DC without prior | 0.945 | 1.059 | 0.229 |
| Coefficient only | 0.940 | 1.061 | 0.241 |
| Base rates | 0.965 | 1.090 | 0.247 |

  The selected model beats every baseline on the hold-out it never saw. A dbt test fails if it ever loses to the base-rate baseline.
- **Monte Carlo:** 10,000 simulations from 6 snapshots; scores sampled from the full Dixon-Coles grid; extra time at one third of the 90-minute rates, then 50/50 penalties; the higher league seed hosts the second leg; neutral final. Knockout snapshots use the real bracket from `fct_knockout_tie`; pre-season uses UEFA's seeding pairs with random draws. A test checks 16 / 8 / 4 / 2 / 1 teams per round in every snapshot.
- **PSG's title probability:** 8.2% pre-season (behind Man City 14.9%, Bayern 14.4%, Real Madrid 13.3%) → 2.0% after the league phase → 8.8% before R16 → 16.5% before QF → 16.4% before SF → 53.8% before the final.
- **Known simplifications:** shoot-outs are 50/50; the pre-season run borrows the global parameters from the league-phase fit; league tie-breakers are points → GD → GF → lots.

---

## xG model

- **Features:** **distance, angle, header, penalty**, the fields all three providers record reliably. ESPN writes situation tags mostly on goals (11 of its 15 "direct free kick" shots are goals, 73%, against 7% in StatsBomb; "fast break" 41% vs 16%), so they would leak the outcome. Situation and assisted are kept only as a StatsBomb ablation.
- **Model:** base rate / logistic / **gradient boosting** (`HistGradientBoosting`, monotone in distance and angle, isotonic calibration), selected by 5-fold CV **grouped by match** on StatsBomb, tested on Wyscout, applied to UCL 2024/25.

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

- StatsBomb's own xG is better (0.264) because it also sees the goalkeeper and defenders (freeze frames), which no other source here has.
- **Ranking transfers** to both other providers (AUC 0.785–0.786). The **level** is 8–9% low on Wyscout and within 2% on UCL 2024/25 (574.5 xG for 587 goals).
- **Outputs:** `ml_xg__shot_predictions`, `ml_xg__team_match`, `ml_xg__player_season`, `ml_xg__evaluation`, `ml_xg__calibration`, `ml_xg__pitch_grid` (1 m cells, foot and header). A test requires the selected model to beat the base rate and its total xG to be within 15% of goals on every set.
- Three matches have no xG (Feyenoord v Inter: no commentary; PSV v Brest and Shakhtar v Bayern: shots without locations); they are flagged with `has_shot_data`, xG null rather than 0.

---

## Serving and dashboards

- **Serving snapshot:** the DAG's last task, `publish_serving_snapshot`, copies gold's 18 reporting tables to `data/warehouse/ucl_serving.duckdb` through a temp file and an atomic rename, with a `serving_meta.snapshot_info` row. The xG training and test sets stay out. DuckDB's HUGEINT sums are cast to BIGINT so served types match Databricks. Superset reads it through a read-only mount.
- **Dashboards as code** (`superset/dashboards.py`, `make dashboards`): 13 SQL datasets, 24 charts, 3 dashboards (Season overview, Tournament simulator, Expected goals), written as a Superset import bundle with name-derived UUIDs. Every chart's query was checked against the snapshot first (189 matches, 618 goals, Liverpool 21 pts, 574.5 xG for 587 goals).
- `superset import-dashboards` silently keeps old charts and datasets, so the build uses `superset import-directory --overwrite`.
- Screenshots in `docs/img/` come from Superset's own "Download as image".

---

## Testing and CI

- **dbt:** 177 data tests inside every pipeline run, model by model.
- **pytest (30 tests):** ingestion parsers, both models on synthetic data (parameter recovery, scoring rules, monotonicity, calibration), Databricks result typing, the serving snapshot, and both DAGs (import, shape, no task-group cycles).
- **CI** (`.github/workflows/ci.yml` → `ci/checks.sh`, also `make ci`): builds the Airflow image, then with only the code copied in (no `.env`, no data): `dbt deps`, a throwaway SQLite Airflow DB, pytest, and `dbt build` on DuckDB over an **empty bronze layer** (`ucl.checks.empty_bronze`). 222 nodes pass; the 15 tests that assert facts about the season are tagged `needs_data` and run only in the pipeline.
- **Cosmos workaround:** Cosmos 1.16 puts every detached (multi-model) test in the folder group of whichever node it rendered last ([astronomer-cosmos#1469](https://github.com/astronomer/astronomer-cosmos/issues/1469)), which made a silver ↔ gold task-group cycle that Airflow 3.5 refuses to parse. A `node_converters` entry for tests rebuilds them in a `multi_model_tests` group (24 tests).
- **Cold-start parse time:** from a cold start the DAG file runs `dbt ls` several times while parsing, more than Airflow's default 30 s import timeout; CI raises it. The running stack is unaffected (Cosmos caches the result).

---

## Bugs found and fixed

| Found by | Problem | Fix |
|---|---|---|
| xG total test | Opta's grid rescaled as if metric: UCL xG 468 for 587 goals, penalties 11.9 m out, goal 6.5 m wide | Landmark-based pitch mapping (574.5 for 587) |
| Data exploration | ESPN situation tags written mostly on goals (outcome leakage) | Features restricted to distance, angle, header, penalty |
| Parity check | `fct_knockout_tie` read without `ORDER BY`: the engines returned rows in different orders, so the same seed consumed random draws differently | Explicit ordering |
| Parity check | The Databricks client inferred column types from values, turning StatsBomb's string `match_id` into integers and changing `GroupKFold`'s folds | Types taken from the SQL schema the API reports |
| Parity check | The bronze sync compared file size only and skipped a regenerated same-size file | Also compares modification time |
| Pipeline run | Unity Catalog answers "schema already exists" with a plain `BadRequest` on a re-run | Look up the schema / volume before creating |
| Bracket test | The final's winner came out null (ESPN sets `advance` only when a next round exists) | Fall back to aggregate, then the shoot-out |
| DAG tests | Cosmos task-group cycle (#1469) | Custom node converter |
| Wyscout counts | Direct free kicks and penalties stored under "Free Kick" were missed by the shot filter | Filter covers both event names |
| Dashboard rebuild | `import-dashboards` kept old charts | `import-directory --overwrite` |

---

## Findings

The headline findings are in the README under [Key findings](README.md#key-findings). In short:

- PSG finished 15th on points but 7th on xG difference in the league phase; the goals-only simulator gave them 2.0% to win the title at that point.
- Only 12.5% of league-phase matches were draws, against 19.6% predicted.
- Coefficient rank and league rank correlate at 0.52; league-phase xG difference correlates at 0.86 with goal difference.
- Bayern had the best xG difference (+19.9) but scored 7.3 goals below their xG; Raphinha scored 8.0 above his.
- **Clearest next improvement:** fit the simulator's strengths on xG as well as goals.

---

## Open questions and risks

- **StatsBomb registration:** the licence asks each user to register (name + email) at statsbomb.com/resource-centre.
- **Coefficient prior is a 5-year measure:** it under-rates newly strong clubs (Brest, Aston Villa) and over-rates fading ones. The simulator shrinks toward it rather than fixing it.
- **ESPN commentary is unofficial and text-based:** a template change would break the parsing; the accepted-values and coverage tests would catch it.
- **xG level on Wyscout is 8–9% low:** ranking transfers, the level doesn't fully; most likely provider-specific shot locations.
- **Cosmos workaround** relies on Cosmos internals (`create_test_task_metadata`, `create_airflow_task`). Drop it once astronomer-cosmos#1469 is fixed; `test_no_task_group_cycles` catches a regression either way.
- **Databricks Free Edition limits:** serverless-only compute with usage quotas.
