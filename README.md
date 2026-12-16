# UCL 2024/25 Lakehouse

An end-to-end data platform for the 2024/25 UEFA Champions League, the first season of the 36-team league phase, won by Paris Saint-Germain (5-0 against Inter in Munich).

Raw data from several sources lands in a **bronze** layer, is cleaned and matched across sources in **silver**, and is modelled into a **gold** star schema. Two models run on top: a **tournament simulator** and an **expected-goals (xG) model** trained on StatsBomb open data, tested on Wyscout, and applied to every 2024/25 UCL shot parsed from ESPN's match commentary. **Apache Superset** dashboards read the results.

> 🚧 Work in progress. See [JOURNAL.md](JOURNAL.md) for the day-by-day log and decisions.

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        ESPN[ESPN API<br/>matches, lineups, stats]
        OF[openfootball<br/>fixtures, public domain]
        SB[StatsBomb Open Data<br/>xG training shots]
        WY[Wyscout public dataset<br/>xG transfer check]
        ELO[UEFA club coefficients<br/>team-strength prior]
    end
    subgraph Airflow
        B[(Bronze<br/>raw, append-only)]
        S[(Silver<br/>typed, deduplicated,<br/>cross-source IDs)]
        G[(Gold<br/>star schema + ML outputs)]
        ML[Simulator + xG<br/>MLflow]
    end
    Sources --> B -->|dbt| S -->|dbt| G
    G --> ML --> G
    G --> SS[Apache Superset]
```

| Layer | Dev (local, CI) | Prod |
|---|---|---|
| Storage + compute | DuckDB | Databricks Free Edition (Unity Catalog) |
| Transforms | dbt (`dbt-duckdb`) | dbt (`dbt-databricks`) |
| Orchestration | Apache Airflow 3 + astronomer-cosmos | same |
| Experiment tracking | MLflow (container) | Databricks-managed MLflow |
| BI | Apache Superset | Apache Superset |

## Quickstart

Requirements: Docker with Compose, about 8 GB of free RAM.

```bash
cp .env.example .env   # then fill in the values (see comments in the file)
make build
make up
```

| Service | URL | Login |
|---|---|---|
| Airflow | http://localhost:8080 | `AIRFLOW_ADMIN_USER` / `AIRFLOW_ADMIN_PASSWORD` from `.env` |
| Superset | http://localhost:8088 | `SUPERSET_ADMIN_USER` / `SUPERSET_ADMIN_PASSWORD` from `.env` |
| MLflow | http://localhost:5000 | none |

Run `make help` for the other commands (`dbt-build TARGET=dev|prod`, `trigger`, `trigger-databricks`, `sync-bronze`, `parity`, `test`, ...).

## Bronze layer

Each source lands under `data/bronze/<source>/<dataset>/ingest_date=YYYY-MM-DD/` as gzipped JSONL. Every line wraps the record exactly as the source sent it:

```json
{"_source": "espn", "_dataset": "match_summary", "_source_url": "...", "_ingested_at": "...", "payload": {...}}
```

Writes are atomic (temp file + rename), and a partition only counts once its `_SUCCESS.json` manifest exists. Ingestion fails loudly when a source breaks its contract (for example, ESPN returning anything other than 189 matches).

| Source | Datasets |
|---|---|
| ESPN | `scoreboard_events`, `match_summary` |
| openfootball | `cl_txt` (raw file), `matches` (parsed) |
| UEFA coefficients | `wikitext` (pinned Wikipedia revision), `clubs` |
| StatsBomb | `competitions`, `matches`, `shots` (shot events only) |
| Wyscout | `competitions`, `teams`, `matches`, `tags`, `event_names`, `shots` |

## Silver layer

dbt models under `dbt/models/silver/`, built and tested on every run (107 data tests):

- **espn/**: matches, teams, lineups, player and team match stats, and **shots parsed from match commentary** (coordinates, body part, situation, assist type).
- **reference/**: openfootball results and UEFA coefficients.
- **conformed/**: `slv_teams` and `slv_matches`, keyed by our own `team_key` through a hand-checked crosswalk seed, with ESPN reconciled against openfootball.
- **xg_training/**: StatsBomb and Wyscout shots.

All three shot sources share one 105 × 68 m pitch frame, checked by a test anchored on the penalty spot. Engine-specific SQL is isolated in `dbt/macros/cross_db.sql`, so the same models build on DuckDB and Databricks.

## Gold layer

A star schema for analytics plus feature tables for the xG model (`dbt/models/gold/`):

| Table | Grain |
|---|---|
| `dim_team`, `dim_player`, `dim_stage` | club (with 2024 UEFA coefficient and pot), player, competition stage |
| `fct_match` | match: scores, half-time, extra time / penalties, advancing team, venue, attendance |
| `fct_team_match` | team × match: goals, league-phase points, possession, passes, tackles, shots |
| `fct_player_match` | player × match squad: starter / sub, goals, assists, shots, cards, saves |
| `fct_shot` | UCL shot: team, player, situation, body part, outcome, x / y, distance, angle |
| `ml_xg__train_statsbomb` / `ml_xg__test_wyscout` / `ml_xg__score_ucl` | one shared feature schema for training, testing and scoring the xG model |
| `ml_sim__*`, `ml_xg__*` (in `ml_outputs/`) | model outputs: title odds, match predictions, shot xG, team / player xG, evaluation, calibration, xG map |

Known truths are tested in gold (144 league-phase matches, 618 goals, Liverpool top on 21 points).

## Tournament simulator

`src/ucl/ml/` fits a **Dixon-Coles** model on 90-minute scores, with each team's strength split into a part explained by its 2024 UEFA coefficient and a ridge-penalised residual the matches must earn.

- **Walk-forward evaluation:** before each of 17 rounds the model is refitted on earlier rounds only. Shrinkage is tuned on league matchdays 2-8, and the 45 knockout matches are held out. On that hold-out the selected model scores log loss 1.042 against 1.059-1.090 for three baselines.
- **Monte Carlo:** 10,000 tournaments from six points in the season, with real two-legged tie mechanics and the actual bracket. PSG's title chances went 8.2% pre-season → 2.1% after finishing 15th in the league phase → 53.8% before the final.
- **Outputs:** written to bronze, exposed as `ml_sim__*` gold tables by dbt, and logged to MLflow.

## xG model

`src/ucl/ml/xg_model.py` trains an expected-goals model on 66,578 StatsBomb shots, tests it on 45,869 Wyscout shots, and scores the 4,571 UCL 2024/25 shots that ESPN logs with a location.

- **Features:** distance, angle, header, penalty, the only fields all three providers record reliably. ESPN's situation tags turned out to be written mostly on goals, which would leak the outcome.
- **One pitch frame:** each provider's grid (Opta for ESPN, Wyscout, StatsBomb) is mapped onto a real 105 × 68 m pitch through its landmarks (posts, six-yard box, penalty spot, box). A straight rescale made the Opta goal 6.5 m wide and cut UCL xG by 20%.
- **Model:** gradient boosting, monotone in distance and angle, isotonically calibrated. Selected over logistic regression and a base rate by 5-fold cross-validation grouped by match.
- **Results:** log loss 0.283 on StatsBomb (base rate 0.331; StatsBomb's own xG, which also sees the defenders, 0.264). Ranking transfers to Wyscout and UCL 2024/25 (AUC 0.785–0.787), and UCL 2024/25 sums to 575 xG for 587 goals.
- **Outputs:** shot, team-match and player-season xG, calibration curves and an xG map, as `ml_xg__*` gold tables; logged to MLflow.

## Two targets, identical results

| | Dev | Prod |
|---|---|---|
| Engine | DuckDB file | Databricks Free Edition (serverless SQL warehouse, Unity Catalog) |
| Bronze | views over `data/bronze/` | Delta tables loaded with `read_files` from the volume `/Volumes/workspace/ucl_bronze/landing` |
| Airflow DAG | `ucl_medallion` | `ucl_medallion_databricks` (adds `sync_bronze_to_databricks`) |
| Command | `make dbt-build` | `make dbt-build TARGET=prod` |

`make parity` runs the same aggregates on both engines and compares them. Current result: 46/46 identical, including row counts, goals, attendance, shot distances and both models' outputs (same data, same seed, same numbers).

## Repository layout

```
airflow/dags/     Airflow DAGs (ucl_medallion, ucl_medallion_databricks)
dbt/              dbt project: models/{bronze,silver,gold}, two targets in profiles.yml
src/ucl/          Python package: ingestion (one module per source), checks, ML, shared helpers
tests/            pytest suite and small licensed fixtures
docker/           Images for Airflow and Superset, Postgres init script
docs/research/    Data source survey and research notes
data/             Local data (gitignored): bronze files, DuckDB warehouse, caches
```

## Data and licences

Only code, dbt models, cross-source ID tables, the public-domain openfootball seed, and aggregated outputs are committed. Raw provider responses stay local. See [docs/research/data-source-survey.md](docs/research/data-source-survey.md) for why each source was chosen or dropped.

- Fixtures from [openfootball](https://github.com/openfootball/champions-league), public domain.
- Shot data for xG training from [StatsBomb Open Data](https://github.com/statsbomb/open-data), used under the StatsBomb Public Data User Agreement (research, non-commercial, no redistribution). The StatsBomb logo will be added to all published analysis.
- 2024 UEFA club coefficients from Wikipedia's [2024–25 UEFA Champions League league phase](https://en.wikipedia.org/wiki/2024%E2%80%9325_UEFA_Champions_League_league_phase) article, CC BY-SA 4.0.
- Wyscout public dataset: Pappalardo et al. (2019), *A public data set of spatio-temporal match events in soccer competitions*, Scientific Data, CC BY 4.0.
