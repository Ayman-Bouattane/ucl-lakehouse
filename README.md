# UCL 2024/25 Lakehouse

[![CI](https://github.com/Ayman-Bouattane/ucl-lakehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/Ayman-Bouattane/ucl-lakehouse/actions/workflows/ci.yml)

An end-to-end data platform for the 2024/25 UEFA Champions League, the first season of the 36-team league phase, won by Paris Saint-Germain (5-0 against Inter in Munich).

Raw data from several sources lands in a **bronze** layer, is cleaned and matched across sources in **silver**, and is modelled into a **gold** star schema. Two models run on top: a **tournament simulator** and an **expected-goals (xG) model** trained on StatsBomb open data, tested on Wyscout, and applied to every 2024/25 UCL shot parsed from ESPN's match commentary. **Apache Superset** dashboards read the results.

[JOURNAL.md](JOURNAL.md) records every design decision and the bugs found along the way, and the full project report is in [docs/ucl-lakehouse-report.pdf](docs/ucl-lakehouse-report.pdf).

## Key findings

### What the analytics show about the season

- **PSG's results lagged behind their play.** They finished **15th** in the league phase but **7th on xG difference** (+7.9). In the round-of-16 first leg they lost 0-1 at home to Liverpool despite **1.68 xG to 0.23**. The simulator, fitted on goals, gave them **2.0%** to win the title at that point; they won the final 5-0 (**2.4 xG to 0.7**).
- **Title odds through the season:** PSG went **8.2%** pre-season (4th favourite behind Man City, Bayern, Real Madrid) → **2.0%** after the league phase → **16.5%** before the quarter-finals → **53.8%** before the final. Arsenal were favourites before the semi-finals (40%).
- **Draws nearly disappeared in the new format:** only **12.5%** of league-phase matches were draws, while the model expected 19.6%. One possible reason: eight different opponents and one 36-team table make every goal count. One season can't confirm it; it stays a hypothesis.
- **Reputation predicts only part of the table:** the rank correlation between 2024 UEFA coefficient and league position is **0.52**. Aston Villa (pot 4) finished 8th; Man City (highest coefficient) 22nd; RB Leipzig 32nd.
- **Home advantage is real:** home teams won **53.5%** of league-phase matches against 34.0% for away teams, and outscored them 1.85 to 1.41 goals per 90 minutes.
- **Chance quality explains the standings:** league-phase xG difference correlates at **0.86** with goal difference and **0.75** with points.
- **Finishing:** Raphinha scored **13 non-penalty goals from 5.0 xG** (+8.0), the biggest over-performance, ahead of Julián Álvarez (+5.0) and Lautaro Martínez (+4.1). Bayern had the season's best xG difference (+19.9) but scored **7.3 goals below** their xG.
- **Where goals come from:** non-penalty shots inside 6 m went in **55%** of the time, from 11-16.5 m 12%, and from beyond 25 m 4%. UCL 2024/25 converted 12.8% of shots (10.9% in the training data), and the model explains most of that by shot location (xG ÷ goals 0.98).

> **Caveat:** the xG model sees only shot location, header and penalty. Part of any "finishing" gap may be chance quality the model can't see (defender and goalkeeper positions).

### What building it taught us

- **A small model with the right prior wins.** With 8 league matches per club, Dixon-Coles shrunk towards UEFA coefficients beats every baseline on 45 held-out knockouts (log loss **1.042** vs 1.059-1.090).
- **Free data can leak the answer.** ESPN tags a shot's situation mostly when it's a goal: 73% of its "direct free kick" shots are goals, against 7% in StatsBomb. Those tags were kept out of the model.
- **Coordinate systems matter as much as models.** Rescaling Opta's grid as if it were in metres made the goal 6.5 m wide and cut UCL xG by 20%. Mapping each provider's pitch landmarks onto a real pitch fixed it: **574.5 xG for 587 goals**.
- **Two engines keep you honest.** Running the same dbt project on DuckDB and Databricks and comparing 46 aggregates exposed two non-determinism bugs (an unordered read and type inference) that a single engine would have hidden.
- **Test the orchestration, not just the data.** A DAG test caught a Cosmos task-group cycle that Airflow 3.5 would refuse to parse.
- **CI doesn't need licensed data.** CI runs every model on an empty bronze layer, so nothing licensed is committed and all 222 dbt nodes still compile and execute on every push.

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
    G -->|publish| SNAP[(ucl_serving.duckdb<br/>read-only snapshot)] --> SS[Apache Superset]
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
make trigger           # run the DuckDB pipeline once: ingest, dbt, ML, serving snapshot (~10 min)
make dashboards        # import the Superset dashboards (defined in superset/dashboards.py)
```

| Service | URL | Login |
|---|---|---|
| Airflow | http://localhost:8080 | `AIRFLOW_ADMIN_USER` / `AIRFLOW_ADMIN_PASSWORD` from `.env` |
| Superset | http://localhost:8088 | `SUPERSET_ADMIN_USER` / `SUPERSET_ADMIN_PASSWORD` from `.env` |
| MLflow | http://localhost:5000 | none |

Run `make help` for the other commands (`dbt-build TARGET=dev|prod`, `trigger-databricks`, `sync-bronze`, `parity`, `test`, `ci`, ...).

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

## Dashboards

Three Apache Superset dashboards, defined as code in [`superset/dashboards.py`](superset/dashboards.py): 13 SQL datasets, 24 charts and the layouts, written out as a Superset import bundle with fixed UUIDs, so `make dashboards` rebuilds them identically on any machine.

| Dashboard | What it shows |
|---|---|
| **Season overview** | matches, goals, attendance; league-phase table with UEFA tie-breakers; goals per match by stage; top scorers; every knockout tie |
| **Tournament simulator** | title chances through the season; stage-by-stage odds and attack / defence ratings at any snapshot; pre-match probabilities vs results; walk-forward evaluation |
| **Expected goals** | model xG surface; shot map per team; xG for / against per team; players' goals minus xG; match xG; calibration and model scores on all three datasets |

<table>
<tr>
<td width="33%"><a href="docs/img/dashboard-season.jpg"><img src="docs/img/dashboard-season.jpg" alt="Season overview dashboard"></a><br><sub><b>Season overview</b></sub></td>
<td width="33%"><a href="docs/img/dashboard-simulator.jpg"><img src="docs/img/dashboard-simulator.jpg" alt="Tournament simulator dashboard"></a><br><sub><b>Tournament simulator</b> (snapshot: after the league phase)</sub></td>
<td width="33%"><a href="docs/img/dashboard-xg.jpg"><img src="docs/img/dashboard-xg.jpg" alt="Expected goals dashboard"></a><br><sub><b>Expected goals</b> (team filter: Paris Saint-Germain)</sub></td>
</tr>
</table>

Superset never opens the dbt working file: DuckDB allows one writer per file, so the DAG's last task (`publish_serving_snapshot`) copies the reporting tables of gold into `data/warehouse/ucl_serving.duckdb` and swaps it in atomically. Superset reads it through a read-only mount. The xG training and test sets are left out of the snapshot.

## Two targets, identical results

| | Dev | Prod |
|---|---|---|
| Engine | DuckDB file | Databricks Free Edition (serverless SQL warehouse, Unity Catalog) |
| Bronze | views over `data/bronze/` | Delta tables loaded with `read_files` from the volume `/Volumes/workspace/ucl_bronze/landing` |
| Airflow DAG | `ucl_medallion` | `ucl_medallion_databricks` (adds `sync_bronze_to_databricks`) |
| Command | `make dbt-build` | `make dbt-build TARGET=prod` |

`make parity` runs the same aggregates on both engines and compares them. Current result: 46/46 identical, including row counts, goals, attendance, shot distances and both models' outputs (same data, same seed, same numbers).

## Tests and CI

- **pytest** (30 tests): ingestion parsers, both models on synthetic data, the Databricks result typing, the serving snapshot, and both DAGs (import cleanly, keep their shape, no task-group cycles).
- **dbt**: 177 data tests, run inside every Airflow pipeline run, model by model.
- **GitHub Actions** ([`ci.yml`](.github/workflows/ci.yml)): builds the Airflow image, runs pytest, and runs `dbt build` on DuckDB over an empty bronze layer, so every model and schema test compiles and executes without any provider data in the repo. The 15 tests that assert facts about the season (tag `needs_data`) run in the pipeline only. `make ci` runs the same checks locally.

## Repository layout

```
airflow/dags/     Airflow DAGs (ucl_medallion, ucl_medallion_databricks)
dbt/              dbt project: models/{bronze,silver,gold}, two targets in profiles.yml
src/ucl/          Python package: ingestion (one module per source), ML, serving snapshot, checks
superset/         Superset dashboards as code
tests/            pytest suite and small licensed fixtures
ci/, .github/     CI checks (also runnable locally with `make ci`)
docker/           Images for Airflow and Superset, Postgres init script
docs/research/    Data source survey and research notes
data/             Local data (gitignored): bronze files, DuckDB warehouse, caches
```

## Data and licences

Only code, dbt models, cross-source ID tables, the public-domain openfootball seed, and aggregated outputs are committed. Raw provider responses stay local. See [docs/research/data-source-survey.md](docs/research/data-source-survey.md) for why each source was chosen or dropped.

- Fixtures from [openfootball](https://github.com/openfootball/champions-league), public domain.
- Shot data for xG training from [StatsBomb Open Data](https://github.com/statsbomb/open-data), used under the StatsBomb Public Data User Agreement (research, non-commercial, no redistribution). The xG dashboard carries the StatsBomb logo.

  <a href="https://github.com/statsbomb/open-data"><img src="https://raw.githubusercontent.com/statsbomb/open-data/master/img/SB%20-%20Icon%20Lockup%20-%20Colour%20positive.png" alt="StatsBomb" height="40"></a>
- UCL 2024/25 matches, line-ups, box scores and match commentary from ESPN's public site API. Only derived tables are used in the dashboards; raw responses are not redistributed.
- 2024 UEFA club coefficients from Wikipedia's [2024–25 UEFA Champions League league phase](https://en.wikipedia.org/wiki/2024%E2%80%9325_UEFA_Champions_League_league_phase) article, CC BY-SA 4.0.
- Wyscout public dataset: Pappalardo et al. (2019), *A public data set of spatio-temporal match events in soccer competitions*, Scientific Data, CC BY 4.0.
