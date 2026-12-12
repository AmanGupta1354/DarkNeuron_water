"""Irrigation model. Needs features.py and irrigation_clean.csv beside it.

    python train_colab.py --check            # every step before training, then stop
    python train_colab.py                    # train on all rows (target pump_label)
    python train_colab.py --original-labels  # train on the file's own label, to see it fail

Steps: load_data -> split_data -> build_candidates -> train -> evaluate -> save
The last 20% of the observed rows (real labels) are kept out of training as a separate check.
"""
import argparse
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, recall_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from features import FEATURES, RAW_FEATURES, add_features

SEED = 42
QUALITY_GATE_AUC = 0.65  # below this the backend ignores the model
RULE_THRESHOLD = 540  # found in EDA: ON above this resistance unless raining


# 1. Load and validate
def load_data(path: str, target: str = "pump_label") -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["timestamp"])
    required = ["timestamp", *RAW_FEATURES, "pump_actual", "pump_label", "label_source"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns {missing}; run data/clean.py again")
    if df[required].isna().any().any():
        raise ValueError("data has missing values")
    if not df.timestamp.is_monotonic_increasing or df.timestamp.duplicated().any():
        raise ValueError("timestamps must be unique and in time order")
    if not set(df[target].unique()) <= {0, 1}:
        raise ValueError(f"{target} must contain only 0 and 1")
    return add_features(df)


# 2. Split in time order
def split_data(df: pd.DataFrame, target: str = "pump_label") -> dict:
    observed = df[df.label_source == "observed"]
    real = observed.iloc[int(len(observed) * 0.8) :]
    rest = df.drop(real.index)
    i, j = int(len(rest) * 0.70), int(len(rest) * 0.85)
    parts = {"train": rest.iloc[:i], "validation": rest.iloc[i:j], "test": rest.iloc[j:]}
    splits = {name: (part[FEATURES], part[target]) for name, part in parts.items()}
    splits["real_check"] = (real[FEATURES], real.pump_actual)
    return splits


# 3. Model definitions, simplest first: a tie on validation F1 goes to the earlier one
def build_candidates() -> dict:
    models = {
        "baseline": (DummyClassifier(strategy="prior"), {}),
        "decision_tree": (DecisionTreeClassifier(random_state=SEED), {"model__max_depth": [2, 3]}),
        "logistic_regression": (LogisticRegression(max_iter=2000), {"model__C": [0.01, 0.1, 1, 10]}),
        "random_forest": (
            RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=-1),
            {"model__max_depth": [4, 8, None], "model__min_samples_leaf": [10, 50]},
        ),
        "hist_gradient_boosting": (
            HistGradientBoostingClassifier(random_state=SEED),
            {"model__learning_rate": [0.02, 0.1], "model__max_depth": [3, 6], "model__max_iter": [100, 300]},
        ),
    }
    return {
        name: (Pipeline([("scale", StandardScaler()), ("model", estimator)]), grid)
        for name, (estimator, grid) in models.items()
    }


def score(truth, pred, proba=None) -> dict:
    out = {
        "f1": f1_score(truth, pred, zero_division=0),
        "recall": recall_score(truth, pred, zero_division=0),
        "accuracy": accuracy_score(truth, pred),
    }
    if proba is not None:
        out["roc_auc"] = roc_auc_score(truth, proba)
    return {k: round(float(v), 4) for k, v in out.items()}


# 4. Tune on train (time-series CV), choose on validation, refit on both
def train(splits: dict) -> tuple[str, Pipeline]:
    (X_train, y_train), (X_val, y_val) = splits["train"], splits["validation"]
    cv = TimeSeriesSplit(n_splits=5)
    fitted, val_f1 = {}, {}
    for name, (pipe, grid) in build_candidates().items():
        search = GridSearchCV(pipe, grid, scoring="f1", cv=cv, n_jobs=-1).fit(X_train, y_train)
        fitted[name] = search.best_estimator_
        val = score(y_val, search.predict(X_val), search.predict_proba(X_val)[:, 1])
        val_f1[name] = val["f1"]
        print(f"{name:24s} CV F1 {search.best_score_:.4f} | validation {val}")
    best_name = max(val_f1, key=val_f1.get)
    best = fitted[best_name].fit(pd.concat([X_train, X_val]), pd.concat([y_train, y_val]))
    return best_name, best


# 5. Test once, compare with baselines, apply the quality gate
def evaluate(best: Pipeline, best_name: str, splits: dict) -> dict:
    X_test, y_test = splits["test"]
    proba = best.predict_proba(X_test)[:, 1]
    pred = (proba >= 0.5).astype(int)
    metrics = score(y_test, pred, proba)

    seen = pd.concat([splits["train"][1], splits["validation"][1]])
    majority = np.full(len(y_test), int(seen.mean() >= 0.5))
    rule = ((X_test.soil_resistance > RULE_THRESHOLD) & (X_test.rain_flag == 0)).astype(int)
    baselines = {"majority": score(y_test, majority), "threshold_rule": score(y_test, rule)}

    X_real, y_real = splits["real_check"]
    real_proba = best.predict_proba(X_real)[:, 1]
    real = score(y_real, (real_proba >= 0.5).astype(int), real_proba)

    print(f"\nSelected {best_name}. Test (used once): {metrics}")
    for name, values in baselines.items():
        print(f"  baseline {name:15s} {values}")
    print(f"Real-label check ({len(y_real)} observed rows never used above): {real}")
    if metrics["f1"] <= baselines["threshold_rule"]["f1"]:
        print("The model does not beat the simple threshold rule.")
    print(classification_report(y_test, pred, zero_division=0))
    print("confusion matrix:\n", confusion_matrix(y_test, pred))
    imp = permutation_importance(best, X_test, y_test, scoring="roc_auc", n_repeats=10, random_state=SEED)
    print("\npermutation importance (drop in AUC):")
    for i in np.argsort(imp.importances_mean)[::-1]:
        print(f"  {FEATURES[i]:18s} {imp.importances_mean[i]:+.4f}")

    usable = min(metrics["roc_auc"], real["roc_auc"]) >= QUALITY_GATE_AUC
    print(f"\nQUALITY GATE (AUC >= {QUALITY_GATE_AUC}): {'PASS' if usable else 'FAIL - backend will use thresholds only'}")
    print("Note: most labels are derived from a threshold rule, so a high score means the model recovered that rule.")
    return {"usable": usable, "metrics": metrics, "real_check": real, "baselines": baselines}


# 6. Save what the backend loads
def save(best: Pipeline, best_name: str, result: dict, target: str, rows: int, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, out / "irrigation_model.joblib")
    meta = {
        "algorithm": best_name,
        "target": target,
        "rows": rows,
        **result,
        "features": FEATURES,
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (out / "model_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"saved to {out}/")


def describe(splits: dict) -> None:
    print(f"features ({len(FEATURES)}): {FEATURES}")
    for name, (X, y) in splits.items():
        print(f"{name:11s} {len(X):6d} rows | pump ON {y.mean():.1%}")
    print(f"models: {list(build_candidates())}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="irrigation_clean.csv")
    ap.add_argument("--original-labels", action="store_true")
    ap.add_argument("--check", action="store_true", help="stop before training")
    ap.add_argument("--out", default="artifacts")
    args = ap.parse_args()

    target = "pump_actual" if args.original_labels else "pump_label"
    df = load_data(args.data, target)
    splits = split_data(df, target)
    print(f"target {target}")
    describe(splits)
    if args.check:
        print("check passed; nothing was trained")
        return

    best_name, best = train(splits)
    result = evaluate(best, best_name, splits)
    rows = len(df) - len(splits["real_check"][0])
    save(best, best_name, result, target, rows, args.out)


if __name__ == "__main__":
    main()
