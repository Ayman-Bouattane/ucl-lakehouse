"""UCL 2024/25 tournament simulator: walk-forward evaluation + Monte Carlo of the bracket.

1. Walk-forward evaluation (no look-ahead): before each round (league matchday or knockout
   leg) every candidate model is refitted on earlier matches only and predicts that round's
   90-minute result. Shrinkage is tuned on league matchdays 2-8; the 46 knockout matches are
   a held-out test that tuning never sees.
2. Monte Carlo: from six snapshots (pre-season ... before the final), 10,000 simulations of
   whatever is still to play. Scores are sampled from the full Dixon-Coles score grid,
   two-legged ties go to extra time (rates / 3) and then a 50/50 shoot-out, and the higher
   league seed hosts the second leg. The final is at a neutral venue.

Outputs land in bronze (source "ml_simulator") so dbt exposes them in gold like any other
source, and the run is logged to MLflow.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ucl.common.bronze import BronzePartition
from ucl.common.warehouse import read_sql, target
from ucl.ml.dixon_coles import MAX_GOALS, DixonColes, standardised_log_coefficient

log = logging.getLogger(__name__)

N_SIMS = 10_000
SEED = 2025
RIDGE_GRID = (0.5, 1.0, 2.0, 4.0, 8.0, 16.0)
TUNING_ROUNDS = range(12, 19)  # league matchdays 2-8
KO_STAGES = ["knockout-round-playoffs", "round-of-16", "quarterfinals", "semifinals", "final"]
REACH_COLUMNS = {  # stage reached -> output column
    "round-of-16": "p_reach_r16",
    "quarterfinals": "p_reach_qf",
    "semifinals": "p_reach_sf",
    "final": "p_reach_final",
    "champion": "p_champion",
}
SNAPSHOTS = [  # name, first stage still to simulate, matches used for fitting
    ("pre_season", "league-phase", None),
    ("after_league_phase", "knockout-round-playoffs", ["league-phase"]),
    ("before_round_of_16", "round-of-16", ["league-phase", "knockout-round-playoffs"]),
    ("before_quarterfinals", "quarterfinals", ["league-phase", "knockout-round-playoffs", "round-of-16"]),
    ("before_semifinals", "semifinals", ["league-phase", "knockout-round-playoffs", "round-of-16", "quarterfinals"]),
    ("before_final", "final", ["league-phase", "knockout-round-playoffs", "round-of-16", "quarterfinals", "semifinals"]),
]


# ---------------------------------------------------------------- data


@dataclass
class SeasonData:
    teams: pd.DataFrame  # team_key, uefa_coefficient_2024
    matches: pd.DataFrame  # fct_match, ordered by kickoff
    ties: pd.DataFrame  # fct_knockout_tie

    @property
    def z(self) -> np.ndarray:
        return standardised_log_coefficient(self.teams.uefa_coefficient_2024)


def load_data() -> SeasonData:
    teams = read_sql("select team_key, team_name, uefa_coefficient_2024 from ucl_gold.dim_team order by team_key")
    matches = read_sql(
        "select match_id, kickoff_utc, stage_slug, round_key, leg, home_team_key, away_team_key, "
        "home_score_90, away_score_90, result_90 from ucl_gold.fct_match order by kickoff_utc, match_id"
    )
    # Explicit ORDER BY everywhere: the simulation walks rows in order, so the row order
    # decides how random draws are consumed. Without it, DuckDB and Databricks return
    # rows differently and the same seed gives (slightly) different results.
    ties = read_sql("select * from ucl_gold.fct_knockout_tie order by tie_id")
    return SeasonData(teams, matches, ties)


def make_model(data: SeasonData, kind: str, ridge: float = 2.0) -> DixonColes:
    teams = list(data.teams.team_key)
    if kind == "dc_coef_prior":
        return DixonColes(teams, data.z, ridge=ridge)
    if kind == "coef_only":
        return DixonColes(teams, data.z, residuals=False)
    if kind == "dc_no_prior":
        return DixonColes(teams, data.z, ridge=ridge, use_prior=False)
    raise ValueError(kind)


def fit(model: DixonColes, m: pd.DataFrame) -> DixonColes:
    return model.fit(m.home_team_key, m.away_team_key, m.home_score_90, m.away_score_90, neutral=m.stage_slug == "final")


# ---------------------------------------------------------------- evaluation


def _scores(p_home, p_draw, p_away, outcome):
    """log loss, ranked probability score and Brier score for one 1X2 forecast."""
    o = {"home": (1, 0, 0), "draw": (0, 1, 0), "away": (0, 0, 1)}[outcome]
    p = (p_home, p_draw, p_away)
    logloss = -np.log(max(p[o.index(1)], 1e-12))
    rps = 0.5 * ((p[0] - o[0]) ** 2 + (p[0] + p[1] - o[0] - o[1]) ** 2)
    brier = sum((pi - oi) ** 2 for pi, oi in zip(p, o, strict=True))
    return logloss, rps, brier


def walk_forward(data: SeasonData) -> pd.DataFrame:
    """Predict every match from round 2 on, using only matches from earlier rounds."""
    candidates = [("dc_coef_prior", r) for r in RIDGE_GRID] + [("coef_only", None), ("dc_no_prior", 1.0)]
    rows = []
    for rk in sorted(data.matches.round_key.unique()):
        train = data.matches[data.matches.round_key < rk]
        test = data.matches[data.matches.round_key == rk]
        if train.empty:
            continue
        freq = train.result_90.value_counts(normalize=True)
        for kind, ridge in candidates + [("base_rate", None)]:
            model = None if kind == "base_rate" else fit(make_model(data, kind, ridge or 1.0), train)
            for m in test.itertuples():
                if model is None:
                    ph, pd_, pa = (freq.get(k, 0.0) for k in ("home", "draw", "away"))
                    xh = xa = None
                else:
                    neutral = m.stage_slug == "final"
                    ph, pd_, pa = model.outcome_probs(m.home_team_key, m.away_team_key, neutral)
                    xh, xa = model.expected_goals(m.home_team_key, m.away_team_key, neutral)
                ll, rps, br = _scores(ph, pd_, pa, m.result_90)
                rows.append({
                    "match_id": m.match_id, "round_key": int(rk), "stage_slug": m.stage_slug,
                    "model": kind if ridge is None or kind != "dc_coef_prior" else f"{kind}_ridge{ridge:g}",
                    "model_family": kind, "ridge": ridge,
                    "home_team_key": m.home_team_key, "away_team_key": m.away_team_key,
                    "p_home": ph, "p_draw": pd_, "p_away": pa,
                    "exp_home_goals": xh, "exp_away_goals": xa, "actual_result_90": m.result_90,
                    "log_loss": ll, "rps": rps, "brier": br,
                })  # fmt: skip
        log.info("walk-forward round %s: %d matches", rk, len(test))
    return pd.DataFrame(rows)


def summarise(preds: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Metrics per model on the tuning window (league MD2-8) and the knockout hold-out."""
    preds = preds.assign(window=np.where(preds.round_key.isin(TUNING_ROUNDS), "league_md2_8", "knockout_holdout"))
    metrics = (
        preds.groupby(["model", "model_family", "ridge", "window"], dropna=False)[["log_loss", "rps", "brier"]]
        .mean().reset_index()
        .merge(preds.groupby(["model", "window"]).size().rename("n_matches").reset_index(), on=["model", "window"])
    )  # fmt: skip
    tuning = metrics[(metrics.window == "league_md2_8") & (metrics.model_family == "dc_coef_prior")]
    best = tuning.sort_values("log_loss").iloc[0]["model"]
    return metrics, best


# ---------------------------------------------------------------- Monte Carlo


class MatchSampler:
    """Draws 90-minute scores for vectors of fixtures from the model's score grids."""

    def __init__(self, model: DixonColes, rng: np.random.Generator):
        self.rng = rng
        self.model = model
        n = model.n
        self.cdf = {}
        for neutral in (False, True):
            grid = np.zeros((n, n, (MAX_GOALS + 1) ** 2))
            for h, th in enumerate(model.teams):
                for a, ta in enumerate(model.teams):
                    if h != a:
                        grid[h, a] = model.score_matrix(th, ta, neutral).ravel()
            self.cdf[neutral] = np.cumsum(grid, axis=2)
        p = model.params_
        self.rate_home = np.exp(p["mu"] + p["home"] + p["att"][:, None] - p["def"][None, :])
        self.rate_away = np.exp(p["mu"] + p["att"][None, :] - p["def"][:, None])

    def play(self, home: np.ndarray, away: np.ndarray, neutral: bool = False) -> tuple[np.ndarray, np.ndarray]:
        u = self.rng.random(len(home))
        flat = (u[:, None] > self.cdf[neutral][home, away]).sum(axis=1)
        return flat // (MAX_GOALS + 1), flat % (MAX_GOALS + 1)

    def extra_time(self, home: np.ndarray, away: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return self.rng.poisson(self.rate_home[home, away] / 3), self.rng.poisson(self.rate_away[home, away] / 3)


def two_leg_tie(s: MatchSampler, seed_hi: np.ndarray, seed_lo: np.ndarray) -> np.ndarray:
    """seed_hi hosts the second leg. Returns the winner per simulation."""
    g1_lo, g1_hi = s.play(seed_lo, seed_hi)  # first leg at the lower seed
    g2_hi, g2_lo = s.play(seed_hi, seed_lo)
    agg_hi, agg_lo = g1_hi + g2_hi, g1_lo + g2_lo
    level = agg_hi == agg_lo
    et_hi, et_lo = s.extra_time(seed_hi, seed_lo)
    agg_hi, agg_lo = agg_hi + et_hi * level, agg_lo + et_lo * level
    shootout_hi = s.rng.random(len(seed_hi)) < 0.5
    hi_wins = (agg_hi > agg_lo) | ((agg_hi == agg_lo) & shootout_hi)
    return np.where(hi_wins, seed_hi, seed_lo)


def final_match(s: MatchSampler, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ga, gb = s.play(a, b, neutral=True)
    et_a, et_b = s.extra_time(a, b)
    level = ga == gb
    ga, gb = ga + et_a * level, gb + et_b * level
    return np.where((ga > gb) | ((ga == gb) & (s.rng.random(len(a)) < 0.5)), a, b)


def simulate_league(s: MatchSampler, fixtures: pd.DataFrame, idx: dict, n: int) -> np.ndarray:
    """Simulate the 144 league matches; returns final rank (0 = 1st) per team per sim, shape (n, 36)."""
    teams = len(idx)
    pts, gd, gf = (np.zeros((n, teams)) for _ in range(3))
    for f in fixtures.itertuples():
        h, a = idx[f.home_team_key], idx[f.away_team_key]
        hg, ag = s.play(np.full(n, h), np.full(n, a))
        pts[:, h] += np.where(hg > ag, 3, np.where(hg == ag, 1, 0))
        pts[:, a] += np.where(ag > hg, 3, np.where(hg == ag, 1, 0))
        gd[:, h] += hg - ag
        gd[:, a] += ag - hg
        gf[:, h] += hg
        gf[:, a] += ag
    key = pts * 1e6 + (gd + 500) * 1e3 + gf + s.rng.random((n, teams))  # points, GD, GF, then lots
    order = np.argsort(-key, axis=1)
    rank = np.empty_like(order)
    rank[np.arange(n)[:, None], order] = np.arange(teams)
    return rank, pts


def actual_league_rank(data: SeasonData, idx: dict) -> np.ndarray:
    """Final league-phase position (0 = 1st) per team: points, goal difference, goals scored."""
    lg = data.matches[data.matches.stage_slug == "league-phase"]
    home = pd.DataFrame({"team": lg.home_team_key, "gf": lg.home_score_90, "ga": lg.away_score_90})
    away = pd.DataFrame({"team": lg.away_team_key, "gf": lg.away_score_90, "ga": lg.home_score_90})
    g = pd.concat([home, away])
    g["pts"] = np.where(g.gf > g.ga, 3, np.where(g.gf == g.ga, 1, 0))
    tbl = g.groupby("team")[["pts", "gf", "ga"]].sum()
    tbl = tbl.assign(gd=tbl.gf - tbl.ga).sort_values(["pts", "gd", "gf"], ascending=False)
    rank = np.empty(len(idx), dtype=int)
    for r, team in enumerate(tbl.index):
        rank[idx[team]] = r
    return rank


def _standard_bracket(rank: np.ndarray, s: MatchSampler, n: int):
    """Pre-season bracket from simulated league ranks (UEFA 2024/25 seeding pairs; draws at random).

    Play-offs: seeds 9/10 v 23/24, 11/12 v 21/22, 13/14 v 19/20, 15/16 v 17/18.
    Round of 16: seeds 1/2 v winners from the 15-18 block, 3/4 v 13/14-19/20 block,
    5/6 v 11/12-21/22 block, 7/8 v 9/10-23/24 block. Then a fixed tree in which
    seeds 1 and 2 can only meet in the final.
    """
    by_rank = np.argsort(rank, axis=1)  # by_rank[:, r] = team index in position r
    reached = {k: np.zeros((n, rank.shape[1]), dtype=bool) for k in REACH_COLUMNS}
    rows = np.arange(n)

    def flip():
        return s.rng.random(n) < 0.5

    # play-off blocks: (high pair, low pair) by 0-based rank
    blocks = {(14, 15, 16, 17): (0, 1), (12, 13, 18, 19): (2, 3), (10, 11, 20, 21): (4, 5), (8, 9, 22, 23): (6, 7)}
    r16_winners = []
    for (h1, h2, l1, l2), (t1, t2) in blocks.items():
        f = flip()
        lo_a = np.where(f, by_rank[:, l1], by_rank[:, l2])
        lo_b = np.where(f, by_rank[:, l2], by_rank[:, l1])
        w_a = two_leg_tie(s, by_rank[:, h1], lo_a)
        w_b = two_leg_tie(s, by_rank[:, h2], lo_b)
        g = flip()
        top_x, top_y = by_rank[:, t1], by_rank[:, t2]
        opp_x, opp_y = np.where(g, w_a, w_b), np.where(g, w_b, w_a)
        for top, opp in ((top_x, opp_x), (top_y, opp_y)):
            reached["round-of-16"][rows, top] = True
            reached["round-of-16"][rows, opp] = True
            r16_winners.append(two_leg_tie(s, top, opp))
    # r16_winners order: seed 1, 2, 3, 4, 5, 6, 7, 8 (top seed of each tie)
    for w in r16_winners:
        reached["quarterfinals"][rows, w] = True
    by_seed = dict(zip(range(8), r16_winners, strict=True))
    qf = [(0, 7), (3, 4), (1, 6), (2, 5)]  # 1v8 & 4v5 in one half, 2v7 & 3v6 in the other
    qf_w = []
    for a, b in qf:
        hi, lo = _order_by_rank(by_seed[a], by_seed[b], rank, rows)
        qf_w.append(two_leg_tie(s, hi, lo))
    for w in qf_w:
        reached["semifinals"][rows, w] = True
    sf_w = []
    for a, b in ((0, 1), (2, 3)):
        hi, lo = _order_by_rank(qf_w[a], qf_w[b], rank, rows)
        sf_w.append(two_leg_tie(s, hi, lo))
    for w in sf_w:
        reached["final"][rows, w] = True
    champ = final_match(s, sf_w[0], sf_w[1])
    reached["champion"][rows, champ] = True
    return reached


def _order_by_rank(x, y, rank, rows):
    """Return (better-ranked, worse-ranked) team per simulation."""
    x_better = rank[rows, x] < rank[rows, y]
    return np.where(x_better, x, y), np.where(x_better, y, x)


def _actual_bracket(data: SeasonData, idx: dict, from_stage: str, s: MatchSampler, n: int, rank: np.ndarray):
    """Simulate the knockout rounds from `from_stage` on, using the real 2024/25 bracket.

    The real tree is recovered from the data: each tie's two slots are either a team that
    entered at that stage (round-of-16 seeds) or the winner of a tie in the previous stage.
    Stages before `from_stage` keep their actual winners.
    """
    rows = np.arange(n)
    ties = data.ties.set_index("tie_id")
    reached = {k: np.zeros((n, len(idx)), dtype=bool) for k in REACH_COLUMNS}
    start = KO_STAGES.index(from_stage)
    winners: dict[str, np.ndarray] = {}  # tie_id -> winner per sim
    rank2d = np.broadcast_to(rank, (n, len(rank)))

    for si, stage in enumerate(KO_STAGES):
        prev = ties[ties.stage_slug == KO_STAGES[si - 1]] if si > 0 else None
        for tie_id, t in ties[ties.stage_slug == stage].iterrows():
            slots = []
            for team in (t.team_a_key, t.team_b_key):
                feeder = None if prev is None else prev.index[prev.winner_team_key == team]
                if feeder is not None and len(feeder) and si >= start:
                    slots.append(winners[feeder[0]])  # whoever won the feeding tie in this sim
                else:
                    slots.append(np.full(n, idx[team]))
            a, b = slots
            if stage in REACH_COLUMNS:
                reached[stage][rows, a] = True
                reached[stage][rows, b] = True
            if si < start:
                winners[tie_id] = np.full(n, idx[t.winner_team_key])
            elif stage == "final":
                winners[tie_id] = final_match(s, a, b)
            else:
                hi, lo = _order_by_rank(a, b, rank2d, rows)
                winners[tie_id] = two_leg_tie(s, hi, lo)
    for tie_id, t in ties.iterrows():  # quarter-finalists etc. = winners of the previous stage
        si = KO_STAGES.index(t.stage_slug)
        nxt = KO_STAGES[si + 1] if si + 1 < len(KO_STAGES) else "champion"
        if nxt in REACH_COLUMNS and nxt != "round-of-16":
            reached[nxt][rows, winners[tie_id]] = True
    return reached


def simulate_snapshot(data: SeasonData, name: str, from_stage: str, fit_stages, ridge: float, n: int, rng):
    idx = {t: i for i, t in enumerate(data.teams.team_key)}
    if fit_stages is None:
        # Pre-season: team strength from the UEFA coefficient only. The 5 global parameters
        # (scoring level, home advantage, ρ, coefficient effects) are borrowed from the league
        # phase fit; no team-specific 2024/25 result is used.
        model = fit(make_model(data, "coef_only"), data.matches[data.matches.stage_slug == "league-phase"])
    else:
        model = fit(make_model(data, "dc_coef_prior", ridge), data.matches[data.matches.stage_slug.isin(fit_stages)])
    s = MatchSampler(model, rng)

    out = {}
    if from_stage == "league-phase":
        rank, pts = simulate_league(s, data.matches[data.matches.stage_slug == "league-phase"], idx, n)
        reached = _standard_bracket(rank, s, n)
        out["p_top8"] = (rank < 8).mean(axis=0)
        out["p_knockout"] = (rank < 24).mean(axis=0)
        out["exp_league_points"] = pts.mean(axis=0)
        out["mean_league_rank"] = rank.mean(axis=0) + 1
    else:
        rank = actual_league_rank(data, idx)
        reached = _actual_bracket(data, idx, from_stage, s, n, rank)
    for stage, col in REACH_COLUMNS.items():
        out[col] = reached[stage].mean(axis=0)

    probs = pd.DataFrame(out).assign(team_key=list(idx), snapshot=name, n_sims=n)
    ratings = pd.DataFrame.from_dict(model.ratings(), orient="index").rename_axis("team_key").reset_index()
    ratings = ratings.assign(snapshot=name, ridge=None if fit_stages is None else ridge,
                             model="coef_only" if fit_stages is None else "dc_coef_prior")  # fmt: skip
    return probs, ratings


# ---------------------------------------------------------------- orchestration


def _records(df: pd.DataFrame) -> list[dict]:
    """DataFrame rows as JSON-safe dicts (numpy scalars -> Python, NaN -> None)."""

    def clean(v):
        if isinstance(v, (list, tuple)):
            return list(v)
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return None
        return v.item() if hasattr(v, "item") else v

    return [{k: clean(v) for k, v in r.items()} for r in df.to_dict(orient="records")]


def run(n_sims: int = N_SIMS) -> dict:
    data = load_data()
    rng = np.random.default_rng(SEED)

    preds = walk_forward(data)
    metrics, best = summarise(preds)
    best_ridge = float(preds.loc[preds.model == best, "ridge"].iloc[0])
    log.info("best model on league MD2-8: %s", best)

    probs, ratings = [], []
    for name, from_stage, fit_stages in SNAPSHOTS:
        p, r = simulate_snapshot(data, name, from_stage, fit_stages, best_ridge, n_sims, rng)
        probs.append(p)
        ratings.append(r)
        log.info("%s: PSG title probability %.3f", name, p.loc[p.team_key == "paris-saint-germain", "p_champion"].iloc[0])
    probs, ratings = pd.concat(probs), pd.concat(ratings)

    run_info = {"target": target(), "n_sims": n_sims, "seed": SEED, "selected_model": best, "selected_ridge": best_ridge,
                "ridge_grid": list(RIDGE_GRID), "mlflow_run_id": None}  # fmt: skip
    run_info["mlflow_run_id"] = _log_mlflow(preds, metrics, probs, ratings, run_info)

    for dataset, df in (("match_predictions", preds), ("evaluation", metrics), ("round_probabilities", probs),
                        ("team_ratings", ratings), ("run_info", pd.DataFrame([run_info]))):  # fmt: skip
        part = BronzePartition("ml_simulator", dataset)
        n = part.write_records(dataset, _records(df), source_url=f"mlflow:{run_info['mlflow_run_id']}")
        part.mark_complete(records=n, **{k: v for k, v in run_info.items() if k != "ridge_grid"})
    return run_info


def _log_mlflow(preds, metrics, probs, ratings, info) -> str | None:
    try:
        import mlflow
    except ImportError:
        return None
    if not os.environ.get("MLFLOW_TRACKING_URI"):
        return None
    mlflow.set_experiment("ucl-tournament-simulator")
    with mlflow.start_run(run_name=f"simulator-{info['target']}") as run:
        mlflow.log_params({k: v for k, v in info.items() if k != "mlflow_run_id"})
        for m in metrics.itertuples():
            for metric in ("log_loss", "rps", "brier"):
                mlflow.log_metric(f"{m.window}.{m.model}.{metric}", getattr(m, metric))
        for p in probs[probs.team_key == "paris-saint-germain"].itertuples():
            mlflow.log_metric(f"psg_title_probability.{p.snapshot}", p.p_champion)
        tmp = "/tmp/ucl_simulator_artifacts"
        os.makedirs(tmp, exist_ok=True)
        for name, df in (("match_predictions", preds), ("evaluation", metrics), ("round_probabilities", probs), ("team_ratings", ratings)):
            df.to_csv(f"{tmp}/{name}.csv", index=False)
            mlflow.log_artifact(f"{tmp}/{name}.csv")
        return run.info.run_id


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
