# Project journal: UCL 2024/25 lakehouse

A running log of what was decided, built and learned, newest entries at the bottom of the log.
It replaces the old [`ucl-player-analytics`](https://github.com/Ayman-Bouattane/ucl-player-analytics) project (SQLite ETL + K-Means + dashboard).

---

## Current status

| | |
|---|---|
| **Phase** | Day 1: scaffold done and the stack is running; data checks next |
| **Last updated** | 2026-12-16 |
| **Next step** | Day-1 data checks (ESPN 189 matches, Sofascore reachability, StatsBomb licence, ClubElo), then `make dbt-prod-debug` once Databricks is configured |
| **Waiting on you** | Databricks workspace URL, HTTP path and token pasted into `.env` |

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
| 2026-12-16 | GitHub | Repo created **private** for now; made public at the end of the week | Avoids showing a half-built project; one command to flip |

### Data sources

| Source | Role | Key? | Committed to git? |
|---|---|---|---|
| ESPN site API | Main match data: results, lineups, player/team match stats | No | No, raw JSON is cached locally |
| openfootball | Public-domain fixtures and results: dbt seed and a reference to check ESPN against | No | **Yes** |
| StatsBomb Open Data | xG training data (about 88k shots) | No | No, loaded at run time; attribution + logo in README |
| Wyscout public dataset (2019, CC BY 4.0) | Test of how well the xG model transfers to another provider | No | No |
| ClubElo | Team-strength ratings for the simulator | No | Derived ratings only |
| Sofascore shot maps | UCL 2024/25 shots, **only if** reachable without bypassing a bot challenge | No | No |
| API-Football (fallback) | Only if ESPN is missing matches | Free key | No |

**Dropped:** FotMob (terms forbid scraping, and it had soccerdata's scraper removed), FBref (xG deleted 2026-01-20), Understat (no UCL coverage), WhoScored (needs CAPTCHA solving, and the data is Opta's), UEFA.com (terms ban scraping), football-data.org and SportMonks (the parts we need are paid).

**What goes in the repo:** code, dbt models, the cross-source ID tables, the openfootball seed, model artefacts and aggregated gold outputs. Raw provider responses stay out (gitignored), and no bot-challenge or CAPTCHA bypass code is shipped.

---

## One-week plan

- [x] **Day 1a:** scaffold the repo, docker compose (Airflow, Superset, MLflow, Postgres), dbt project with DuckDB + Databricks targets
- [ ] **Day 1b:** Databricks connection check (`make dbt-prod-debug`). Data checks: ESPN returns all 189 matches; Sofascore shot map reachable without a challenge; StatsBomb licence read and shots counted; ClubElo ratings for all 36 clubs
- [ ] **Day 2:** bronze ingestion (ESPN, openfootball, StatsBomb, ClubElo) as Airflow tasks
- [ ] **Day 3:** silver models (typing, deduplication, team/player ID tables across sources) + dbt tests
- [ ] **Day 4:** gold star schema (fct_match, fct_shot, fct_player_match, dims) + Databricks prod target
- [ ] **Day 5:** tournament simulator (Dixon-Coles + Elo prior + Monte Carlo of league phase and knockouts), scored as a match predictor (log loss / RPS vs an Elo baseline)
- [ ] **Day 6:** xG model (logistic baseline → calibrated gradient boosting, trained on StatsBomb, checked on Wyscout, tracked in MLflow); applied to UCL 2024/25 only if the Sofascore check passed
- [ ] **Day 7:** Superset dashboards, GitHub Actions CI (`dbt build` on DuckDB), README with architecture diagram and screenshots, archive the old repo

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

---

## Open questions and risks

- **Sofascore reachability:** if the day-1 check fails, the xG model is benchmarked on StatsBomb + Wyscout only, and UCL 2024/25 shot xG moves to the roadmap.
- **StatsBomb licence:** the licence PDF hasn't been read yet; confirm the non-commercial and attribution terms on day 1.
- **ClubElo API down (502):** fall back to the data embedded in the website, or compute Elo from results.
- **Databricks Free Edition limits:** serverless-only compute with usage quotas; check that dbt runs fit before relying on it daily.
