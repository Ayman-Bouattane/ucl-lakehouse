"""Expected goals (xG): trained on StatsBomb, tested on Wyscout, applied to UCL 2024/25 (ESPN).

Features are limited to what all three sources record reliably: shot location (distance and
angle to goal, on the shared 105 x 68 m frame), header, and penalty. ESPN's situation tags
("from a direct free kick", "following a fast break", ...) are written mostly when the shot is
a goal (73% of tagged direct free kicks are goals, against 7% in StatsBomb), so they would leak
the outcome into the features. The richer StatsBomb feature set (situation + assisted) is kept
as an ablation, evaluated on StatsBomb only, to measure what the portable set gives up.

Evaluation
    statsbomb_cv      5-fold cross-validation grouped by match (out-of-fold predictions),
                      with StatsBomb's own xG (which also sees the goalkeeper and defenders)
                      on the same shots as the benchmark
    wyscout_transfer  model fitted on all StatsBomb shots, scored on Wyscout 2017/18
    ucl_2024_25       same model on the UCL 2024/25 shots (outcomes are known, never trained on)

The selected model (lowest StatsBomb cross-validated log loss among the portable models)
scores every UCL 2024/25 shot. Outputs land in bronze (source "ml_xg") and are logged to MLflow.
"""

from __future__ import annotations

import logging
import os
import pickle

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from ucl.common.warehouse import read_sql, target
from ucl.ml.outputs import write_to_bronze

log = logging.getLogger(__name__)

SEED = 2025
N_FOLDS = 5
N_BINS = 10
EPS = 1e-4  # predictions are clipped to [EPS, 1 - EPS] so log loss stays finite

PORTABLE = ["distance_m", "angle_rad", "is_header", "is_penalty"]
SITUATIONS = ["fast_break", "corner", "set_piece", "direct_free_kick"]  # open_play is the reference
FULL = PORTABLE + [f"situation_{s}" for s in SITUATIONS] + ["is_assisted"]

PORTABLE_MODELS = ["base_rate", "logistic", "gbm"]
TABLES = {
    "statsbomb": "ml_xg__train_statsbomb",
    "wyscout": "ml_xg__test_wyscout",
    "ucl": "ml_xg__score_ucl",
}


# ---------------------------------------------------------------- data


def load_data() -> dict[str, pd.DataFrame]:
    """The three feature tables, booleans as 0/1 (Databricks returns them as text)."""
    out = {}
    for name, table in TABLES.items():
        out[name] = read_sql(
            f"""
            select
                shot_id, match_id,
                case when is_goal then 1 else 0 end as is_goal,
                distance_m, angle_rad,
                case when is_header then 1 else 0 end as is_header,
                situation,
                case when is_assisted then 1 when not is_assisted then 0 end as is_assisted,
                provider_xg
            from ucl_gold.{table}
            order by shot_id
            """
        )
        log.info("%s: %d shots", table, len(out[name]))
    return out


def features(df: pd.DataFrame, full: bool = False) -> pd.DataFrame:
    X = pd.DataFrame(
        {
            "distance_m": df.distance_m.astype(float),
            "angle_rad": df.angle_rad.astype(float),
            "is_header": df.is_header.astype(int),
            "is_penalty": (df.situation == "penalty").astype(int),
        },
        index=df.index,
    )
    if full:
        for s in SITUATIONS:
            X[f"situation_{s}"] = (df.situation == s).astype(int)
        X["is_assisted"] = df.is_assisted.fillna(0).astype(int)
    return X


# ---------------------------------------------------------------- models


class BaseRate:
    """Goal rate of penalties and of all other shots: the no-skill benchmark."""

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> BaseRate:
        pen = X.is_penalty.to_numpy() == 1
        self.rates_ = (float(y[~pen].mean()), float(y[pen].mean()) if pen.any() else 0.75)
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        p = np.where(X.is_penalty.to_numpy() == 1, self.rates_[1], self.rates_[0])
        return np.column_stack([1 - p, p])


def _logistic_terms(X) -> np.ndarray:
    X = np.asarray(X, dtype=float)
    d, header = X[:, 0], X[:, 2]
    # log distance bends the curve near goal; header x distance lets headers fade faster.
    return np.column_stack([X, np.log1p(d), header * d])


def make_model(kind: str, n_features: int = len(PORTABLE)):
    if kind == "base_rate":
        return BaseRate()
    if kind == "logistic":
        return make_pipeline(
            FunctionTransformer(_logistic_terms), StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)
        )
    if kind in ("gbm", "gbm_full"):
        # Monotone in the geometry: farther never helps, a wider angle never hurts.
        monotonic = [-1, 1] + [0] * (n_features - 2)
        gbm = HistGradientBoostingClassifier(
            learning_rate=0.05, max_iter=300, max_leaf_nodes=15, min_samples_leaf=200,
            l2_regularization=1.0, monotonic_cst=monotonic, early_stopping=False, random_state=SEED,
        )  # fmt: skip
        # Isotonic recalibration on internal folds: boosted trees are often slightly over-confident.
        return CalibratedClassifierCV(gbm, method="isotonic", cv=3)
    raise ValueError(kind)


def predict(model, X: pd.DataFrame) -> np.ndarray:
    return np.clip(model.predict_proba(X)[:, 1], EPS, 1 - EPS)


def cross_validated(df: pd.DataFrame, kind: str) -> np.ndarray:
    """Out-of-fold predictions, folds grouped by match so no match is in train and test."""
    full = kind == "gbm_full"
    X, y = features(df, full=full), df.is_goal.to_numpy()
    oof = np.zeros(len(df))
    for train_idx, test_idx in GroupKFold(n_splits=N_FOLDS).split(X, y, groups=df.match_id):
        model = make_model(kind, X.shape[1]).fit(X.iloc[train_idx], y[train_idx])
        oof[test_idx] = predict(model, X.iloc[test_idx])
    return oof


# ---------------------------------------------------------------- evaluation


def scores(y: np.ndarray, p: np.ndarray) -> dict:
    p = np.clip(p, EPS, 1 - EPS)
    bins = calibration_bins(y, p)
    ece = float((bins.n_shots * (bins.mean_xg - bins.goal_rate).abs()).sum() / len(y))
    return {
        "n_shots": int(len(y)),
        "goals": int(y.sum()),
        "sum_xg": float(p.sum()),
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "brier": float(brier_score_loss(y, p)),
        "roc_auc": float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else None,
        "ece": ece,
    }


def calibration_bins(y: np.ndarray, p: np.ndarray, n_bins: int = N_BINS) -> pd.DataFrame:
    """Equal-count bins of predicted xG: mean prediction against the observed goal rate."""
    order = np.argsort(p, kind="stable")
    rows = []
    for i, idx in enumerate(np.array_split(order, n_bins), start=1):
        rows.append({"bin": i, "n_shots": len(idx), "mean_xg": float(p[idx].mean()), "goal_rate": float(y[idx].mean())})
    return pd.DataFrame(rows)


def pitch_grid(model) -> pd.DataFrame:
    """xG of a non-penalty shot from every 1 m cell of the attacking half, foot and header."""
    xs, ys = np.arange(53.0, 105.0) + 0.5, np.arange(0.0, 68.0) + 0.5
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    dx, dy = 105.0 - gx.ravel(), np.abs(gy.ravel() - 34.0)
    distance = np.hypot(dx, dy)
    angle = np.arctan2(7.32 * dx, dx**2 + dy**2 - 3.66**2)
    angle = np.where(angle < 0, angle + np.pi, angle)
    out = []
    for header in (0, 1):
        X = pd.DataFrame({"distance_m": distance, "angle_rad": angle, "is_header": header, "is_penalty": 0})
        out.append(pd.DataFrame({"x_m": gx.ravel(), "y_m": gy.ravel(), "is_header": bool(header), "xg": predict(model, X)}))
    return pd.concat(out, ignore_index=True)


# ---------------------------------------------------------------- run


def run() -> dict:
    data = load_data()
    sb, wy, ucl = data["statsbomb"], data["wyscout"], data["ucl"]
    y_sb = sb.is_goal.to_numpy()

    evaluation, calibration = [], []

    def record(model: str, dataset: str, y: np.ndarray, p: np.ndarray) -> None:
        evaluation.append({"model": model, "dataset": dataset, **scores(y, p)})
        calibration.append(calibration_bins(y, p).assign(model=model, dataset=dataset))

    # 1. StatsBomb, cross-validated: portable models, the full-feature ablation, StatsBomb's xG.
    for kind in PORTABLE_MODELS + ["gbm_full"]:
        record(kind, "statsbomb_cv", y_sb, cross_validated(sb, kind))
        log.info("statsbomb_cv %-9s log loss %.4f", kind, evaluation[-1]["log_loss"])
    record("statsbomb_provider", "statsbomb_cv", y_sb, sb.provider_xg.to_numpy(dtype=float))

    cv = pd.DataFrame(evaluation).query("dataset == 'statsbomb_cv' and model in @PORTABLE_MODELS")
    selected = str(cv.sort_values("log_loss").iloc[0].model)

    # 2. Fit the portable models on all StatsBomb shots; test on Wyscout, score UCL 2024/25.
    X_sb = features(sb)
    fitted = {kind: make_model(kind).fit(X_sb, y_sb) for kind in PORTABLE_MODELS}
    ucl_pred = pd.DataFrame({"shot_id": ucl.shot_id})
    for kind, model in fitted.items():
        record(kind, "wyscout_transfer", wy.is_goal.to_numpy(), predict(model, features(wy)))
        ucl_pred[f"xg_{kind}"] = predict(model, features(ucl))
        record(kind, "ucl_2024_25", ucl.is_goal.to_numpy(), ucl_pred[f"xg_{kind}"].to_numpy())
    ucl_pred["xg"] = ucl_pred[f"xg_{selected}"]
    ucl_pred["model"] = selected

    evaluation = pd.DataFrame(evaluation)
    evaluation["is_selected"] = evaluation.model == selected
    calibration = pd.concat(calibration, ignore_index=True)
    grid = pitch_grid(fitted[selected])

    run_info = {
        "target": target(), "seed": SEED, "n_folds": N_FOLDS, "selected_model": selected,
        "features": PORTABLE, "ablation_features": FULL, "n_train_shots": int(len(sb)),
        "mlflow_run_id": None,
    }  # fmt: skip
    run_info["mlflow_run_id"] = _log_mlflow(fitted[selected], evaluation, calibration, ucl_pred, run_info)

    write_to_bronze("ml_xg", {"shot_predictions": ucl_pred, "evaluation": evaluation, "calibration": calibration,
                              "pitch_grid": grid, "run_info": pd.DataFrame([run_info])}, run_info)  # fmt: skip
    log.info("selected %s; UCL 2024/25: %d shots, %.1f xG, %d goals", selected, len(ucl_pred),
             ucl_pred.xg.sum(), int(ucl.is_goal.sum()))  # fmt: skip
    return run_info


def _log_mlflow(model, evaluation, calibration, ucl_pred, info) -> str | None:
    try:
        import mlflow
    except ImportError:
        return None
    if not os.environ.get("MLFLOW_TRACKING_URI"):
        return None
    mlflow.set_experiment("ucl-xg-model")
    with mlflow.start_run(run_name=f"xg-{info['target']}") as run:
        mlflow.log_params({k: (",".join(v) if isinstance(v, list) else v) for k, v in info.items() if k != "mlflow_run_id"})
        for e in evaluation.itertuples():
            for metric in ("log_loss", "brier", "roc_auc", "ece"):
                value = getattr(e, metric)
                if value is not None and not pd.isna(value):
                    mlflow.log_metric(f"{e.dataset}.{e.model}.{metric}", float(value))
        tmp = "/tmp/ucl_xg_artifacts"
        os.makedirs(tmp, exist_ok=True)
        for name, df in (("evaluation", evaluation), ("calibration", calibration), ("ucl_shot_xg", ucl_pred)):
            df.to_csv(f"{tmp}/{name}.csv", index=False)
            mlflow.log_artifact(f"{tmp}/{name}.csv")
        with open(f"{tmp}/xg_model.pkl", "wb") as fh:
            pickle.dump(model, fh)
        mlflow.log_artifact(f"{tmp}/xg_model.pkl", artifact_path="model")
        return run.info.run_id


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
