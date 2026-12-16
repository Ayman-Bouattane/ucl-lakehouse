import numpy as np
import pandas as pd
import pytest

from ucl.ml.outputs import json_records
from ucl.ml.xg_model import (
    PORTABLE,
    calibration_bins,
    cross_validated,
    features,
    make_model,
    pitch_grid,
    predict,
    scores,
)


@pytest.fixture(scope="module")
def shots():
    """Synthetic shots whose true goal probability falls with distance and rises with angle."""
    rng = np.random.default_rng(0)
    n = 6000
    dx, dy = rng.uniform(1, 35, n), rng.uniform(-20, 20, n)
    distance = np.hypot(dx, dy)
    angle = np.arctan2(7.32 * dx, dx**2 + dy**2 - 3.66**2)
    angle = np.where(angle < 0, angle + np.pi, angle)
    header = rng.random(n) < 0.15
    penalty = rng.random(n) < 0.02
    distance = np.where(penalty, 11.0, distance)
    angle = np.where(penalty, 0.6545, angle)
    logit = -0.8 - 0.12 * distance + 1.2 * angle - 0.8 * header
    p = np.where(penalty, 0.76, 1 / (1 + np.exp(-logit)))
    return pd.DataFrame(
        {
            "shot_id": [f"s{i}" for i in range(n)],
            "match_id": [f"m{i // 25}" for i in range(n)],
            "is_goal": (rng.random(n) < p).astype(int),
            "distance_m": distance,
            "angle_rad": angle,
            "is_header": header.astype(int),
            "situation": np.where(penalty, "penalty", "open_play"),
            "is_assisted": rng.integers(0, 2, n),
            "provider_xg": p,
        }
    )


def test_features_portable_and_full(shots):
    assert list(features(shots).columns) == PORTABLE
    full = features(shots, full=True)
    assert "is_assisted" in full.columns and "situation_corner" in full.columns
    assert features(shots).is_penalty.sum() == (shots.situation == "penalty").sum()


def test_models_beat_base_rate_out_of_fold(shots):
    y = shots.is_goal.to_numpy()
    base = scores(y, cross_validated(shots, "base_rate"))["log_loss"]
    for kind in ("logistic", "gbm"):
        s = scores(y, cross_validated(shots, kind))
        assert s["log_loss"] < base, kind
        assert 0.85 < s["sum_xg"] / s["goals"] < 1.15, kind  # calibrated in total


def test_gbm_is_monotone_in_distance(shots):
    model = make_model("gbm").fit(features(shots), shots.is_goal.to_numpy())
    d = np.linspace(3, 35, 30)
    X = pd.DataFrame({"distance_m": d, "angle_rad": 0.4, "is_header": 0, "is_penalty": 0})
    assert np.all(np.diff(predict(model, X)) <= 1e-12)


def test_predictions_are_clipped_probabilities(shots):
    model = make_model("logistic").fit(features(shots), shots.is_goal.to_numpy())
    p = predict(model, features(shots))
    assert p.min() > 0 and p.max() < 1


def test_calibration_bins_cover_every_shot():
    y = np.array([0, 0, 1, 0, 1, 1, 0, 0, 0, 1])
    p = np.linspace(0.05, 0.95, 10)
    bins = calibration_bins(y, p, n_bins=5)
    assert bins.n_shots.sum() == 10 and list(bins.bin) == [1, 2, 3, 4, 5]
    assert bins.mean_xg.is_monotonic_increasing


def test_pitch_grid_peaks_near_goal(shots):
    model = make_model("logistic").fit(features(shots), shots.is_goal.to_numpy())
    grid = pitch_grid(model)
    assert len(grid) == 52 * 68 * 2
    foot = grid[~grid.is_header]
    best = foot.loc[foot.xg.idxmax()]
    assert best.x_m > 95 and abs(best.y_m - 34) < 4


def test_json_records_are_json_safe():
    df = pd.DataFrame({"a": [np.int64(1), np.int64(2)], "b": [np.float64(0.5), np.nan], "c": [[1, 2], (3,)]})
    assert json_records(df) == [{"a": 1, "b": 0.5, "c": [1, 2]}, {"a": 2, "b": None, "c": [3]}]
