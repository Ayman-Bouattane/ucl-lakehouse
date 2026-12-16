"""Dixon-Coles match model with a UEFA-coefficient prior and ridge shrinkage.

Goals in a match are Poisson with rates

    log λ_home = μ + h·home_venue + att[home] − def[away]
    log λ_away = μ                + att[away] − def[home]

and the Dixon-Coles τ term corrects the joint probability of the four low scores
(0-0, 1-0, 0-1, 1-1) through ρ.

Team strengths are split into a part explained by the club's 2024 UEFA coefficient and a
residual the matches must earn:

    att_i = β_att · z_i + u_i        def_i = β_def · z_i + v_i

where z is the standardised log-coefficient. The residuals get an L2 penalty λ·Σ(u² + v²),
so with few matches a team sits near what its coefficient implies and moves away only as
evidence accumulates. λ → ∞ gives a coefficient-only model; β fixed at 0 gives plain
ridge Dixon-Coles. Only 90-minute scores are used (extra time is a different game).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize
from scipy.stats import poisson

MAX_GOALS = 10


@dataclass
class DixonColes:
    teams: list[str]
    z: np.ndarray  # standardised log UEFA coefficient, aligned with teams
    ridge: float = 1.0  # λ: penalty on residual strengths
    use_prior: bool = True  # False: β fixed at 0 (no coefficient information)
    residuals: bool = True  # False: strengths come from the coefficient only
    params_: dict = field(default_factory=dict, init=False)

    def __post_init__(self):
        self.index = {t: i for i, t in enumerate(self.teams)}
        self.n = len(self.teams)

    # ---------- parameter vector layout ----------
    def _unpack(self, x: np.ndarray) -> dict:
        n = self.n
        p = {"mu": x[0], "home": x[1], "rho": np.tanh(x[2]) * 0.3, "b_att": x[3], "b_def": x[4]}
        if not self.use_prior:
            p["b_att"] = p["b_def"] = 0.0
        u = x[5 : 5 + n] if self.residuals else np.zeros(n)
        v = x[5 + n : 5 + 2 * n] if self.residuals else np.zeros(n)
        p["att"] = p["b_att"] * self.z + u
        p["def"] = p["b_def"] * self.z + v
        p["u"], p["v"] = u, v
        return p

    def _n_params(self) -> int:
        return 5 + (2 * self.n if self.residuals else 0)

    # ---------- likelihood ----------
    @staticmethod
    def _tau(x, y, lh, la, rho):
        t = np.ones_like(lh)
        t = np.where((x == 0) & (y == 0), 1 - lh * la * rho, t)
        t = np.where((x == 0) & (y == 1), 1 + lh * rho, t)
        t = np.where((x == 1) & (y == 0), 1 + la * rho, t)
        t = np.where((x == 1) & (y == 1), 1 - rho, t)
        return np.clip(t, 1e-10, None)

    def _rates(self, p, hi, ai, venue):
        lh = np.exp(p["mu"] + p["home"] * venue + p["att"][hi] - p["def"][ai])
        la = np.exp(p["mu"] + p["att"][ai] - p["def"][hi])
        return lh, la

    def _neg_log_lik(self, x, hi, ai, venue, hg, ag):
        p = self._unpack(x)
        lh, la = self._rates(p, hi, ai, venue)
        ll = (
            poisson.logpmf(hg, lh)
            + poisson.logpmf(ag, la)
            + np.log(self._tau(hg, ag, lh, la, p["rho"]))
        ).sum()
        penalty = self.ridge * (np.sum(p["u"] ** 2) + np.sum(p["v"] ** 2))
        return -ll + penalty

    # ---------- public API ----------
    def fit(self, home: list[str], away: list[str], home_goals, away_goals, neutral=None) -> DixonColes:
        hi = np.array([self.index[t] for t in home])
        ai = np.array([self.index[t] for t in away])
        venue = 1.0 - np.asarray(neutral if neutral is not None else np.zeros(len(hi)), dtype=float)
        hg, ag = np.asarray(home_goals), np.asarray(away_goals)
        x0 = np.zeros(self._n_params())
        x0[0], x0[1] = np.log(1.4), 0.2
        res = minimize(self._neg_log_lik, x0, args=(hi, ai, venue, hg, ag), method="L-BFGS-B")
        self.params_ = self._unpack(res.x)
        self.params_["converged"] = bool(res.success)
        return self

    def expected_goals(self, home: str, away: str, neutral: bool = False) -> tuple[float, float]:
        p = self.params_
        lh, la = self._rates(p, np.array([self.index[home]]), np.array([self.index[away]]), 0.0 if neutral else 1.0)
        return float(lh[0]), float(la[0])

    def score_matrix(self, home: str, away: str, neutral: bool = False) -> np.ndarray:
        lh, la = self.expected_goals(home, away, neutral)
        g = np.arange(MAX_GOALS + 1)
        m = np.outer(poisson.pmf(g, lh), poisson.pmf(g, la))
        xs, ys = np.meshgrid(g, g, indexing="ij")
        m *= self._tau(xs, ys, np.full_like(m, lh), np.full_like(m, la), self.params_["rho"])
        return m / m.sum()

    def outcome_probs(self, home: str, away: str, neutral: bool = False) -> tuple[float, float, float]:
        m = self.score_matrix(home, away, neutral)
        return float(np.tril(m, -1).sum()), float(np.trace(m)), float(np.triu(m, 1).sum())

    def ratings(self) -> dict[str, dict[str, float]]:
        p = self.params_
        return {
            t: {"attack": float(p["att"][i]), "defence": float(p["def"][i]), "overall": float(p["att"][i] + p["def"][i])}
            for t, i in self.index.items()
        }


def standardised_log_coefficient(coefficients: np.ndarray) -> np.ndarray:
    lc = np.log(np.asarray(coefficients, dtype=float))
    return (lc - lc.mean()) / lc.std()
