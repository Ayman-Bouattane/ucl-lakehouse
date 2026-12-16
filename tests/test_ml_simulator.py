import numpy as np
import pytest

from ucl.ml.dixon_coles import DixonColes, standardised_log_coefficient
from ucl.ml.simulator import MatchSampler, _scores, final_match, two_leg_tie


@pytest.fixture(scope="module")
def synthetic():
    """A 6-team league with known strengths, double round-robin played 30 times."""
    rng = np.random.default_rng(0)
    teams = [f"t{i}" for i in range(6)]
    true_att = np.array([0.5, 0.3, 0.1, -0.1, -0.3, -0.5])
    true_def = true_att.copy()
    home, away, hg, ag = [], [], [], []
    for _ in range(30):
        for i in range(6):
            for j in range(6):
                if i != j:
                    lh = np.exp(0.1 + 0.25 + true_att[i] - true_def[j])
                    la = np.exp(0.1 + true_att[j] - true_def[i])
                    home.append(teams[i]), away.append(teams[j])
                    hg.append(rng.poisson(lh)), ag.append(rng.poisson(la))
    coeffs = np.exp(true_att * 2) * 50  # coefficient correlated with true strength
    return teams, coeffs, home, away, np.array(hg), np.array(ag)


def test_standardised_log_coefficient_is_centred():
    z = standardised_log_coefficient(np.array([10.0, 20.0, 40.0, 80.0]))
    assert abs(z.mean()) < 1e-12 and abs(z.std() - 1) < 1e-12


def test_fit_recovers_strength_order_and_home_advantage(synthetic):
    teams, coeffs, home, away, hg, ag = synthetic
    dc = DixonColes(teams, standardised_log_coefficient(coeffs), ridge=1.0).fit(home, away, hg, ag)
    overall = [dc.ratings()[t]["overall"] for t in teams]
    assert overall == sorted(overall, reverse=True)
    assert 0.15 < dc.params_["home"] < 0.35


def test_outcome_probabilities_sum_to_one_and_neutral_is_symmetric(synthetic):
    teams, coeffs, home, away, hg, ag = synthetic
    dc = DixonColes(teams, standardised_log_coefficient(coeffs), ridge=1.0).fit(home, away, hg, ag)
    ph, pd_, pa = dc.outcome_probs("t0", "t5")
    assert abs(ph + pd_ + pa - 1) < 1e-9 and ph > pa
    h1, _, a1 = dc.outcome_probs("t2", "t3", neutral=True)
    _, _, a2 = dc.outcome_probs("t3", "t2", neutral=True)
    assert abs(h1 - a2) < 1e-9


def test_coefficient_only_model_has_no_residuals(synthetic):
    teams, coeffs, home, away, hg, ag = synthetic
    dc = DixonColes(teams, standardised_log_coefficient(coeffs), residuals=False).fit(home, away, hg, ag)
    assert np.allclose(dc.params_["u"], 0) and np.allclose(dc.params_["v"], 0)


def test_scores_known_values():
    # A certain, correct forecast scores perfectly; a uniform one has log loss ln(3).
    assert _scores(1.0, 0.0, 0.0, "home") == pytest.approx((0.0, 0.0, 0.0), abs=1e-9)
    ll, rps, brier = _scores(1 / 3, 1 / 3, 1 / 3, "draw")
    assert ll == pytest.approx(np.log(3)) and brier == pytest.approx(2 / 3)
    assert rps == pytest.approx(0.5 * ((1 / 3) ** 2 + (1 / 3) ** 2))


def test_knockout_simulation_returns_one_of_the_two_and_favours_the_stronger(synthetic):
    teams, coeffs, home, away, hg, ag = synthetic
    dc = DixonColes(teams, standardised_log_coefficient(coeffs), ridge=1.0).fit(home, away, hg, ag)
    s = MatchSampler(dc, np.random.default_rng(1))
    n = 4000
    strong, weak = np.full(n, 0), np.full(n, 5)
    w = two_leg_tie(s, strong, weak)
    assert set(np.unique(w)) <= {0, 5}
    assert (w == 0).mean() > 0.8
    f = final_match(s, strong, weak)
    assert set(np.unique(f)) <= {0, 5} and (f == 0).mean() > 0.6
