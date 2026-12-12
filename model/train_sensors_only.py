"""Train on the four sensor columns only; target = the file's pump_actual.

    python train_sensors_only.py --data ../data/irrigation_clean.csv

Saved to artifacts_sensors_only/. The app's model is not touched.
"""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit

from train_colab import build_candidates, score

INPUTS = ["soil_resistance", "temperature_C", "humidity_pct", "rain_flag"]
TARGET = "pump_actual"


def run(df: pd.DataFrame, title: str):
    X, y = df[INPUTS], df[TARGET]
    i, j = int(len(df) * 0.70), int(len(df) * 0.85)
    print(f"\n== {title}: {len(df)} rows (train {i}, validation {j - i}, test {len(df) - j})")
    fitted, val_f1 = {}, {}
    for name, (pipe, grid) in build_candidates().items():
        search = GridSearchCV(pipe, grid, scoring="f1", cv=TimeSeriesSplit(5), n_jobs=-1).fit(X.iloc[:i], y.iloc[:i])
        fitted[name] = search.best_estimator_
        val = score(y.iloc[i:j], search.predict(X.iloc[i:j]), search.predict_proba(X.iloc[i:j])[:, 1])
        val_f1[name] = val["f1"]
        print(f"  {name:24s} validation {val}")
    best_name = max(val_f1, key=val_f1.get)
    best = clone(fitted[best_name]).fit(X.iloc[:j], y.iloc[:j])
    proba = best.predict_proba(X.iloc[j:])[:, 1]
    test = score(y.iloc[j:], (proba >= 0.5).astype(int), proba)
    majority = round(float(max(y.iloc[j:].mean(), 1 - y.iloc[j:].mean())), 4)
    print(f"selected {best_name}; test {test}; always-guess-majority accuracy {majority}")
    return best, {"algorithm": best_name, "rows": len(df), "test": test, "majority_accuracy": majority}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="irrigation_clean.csv")
    ap.add_argument("--out", default="artifacts_sensors_only")
    args = ap.parse_args()

    df = pd.read_csv(args.data)
    model, all_rows = run(df, "ALL ROWS")
    _, observed = run(df[df.label_source == "observed"], "FIRST 720 ROWS, for comparison")

    out = Path(args.out)
    out.mkdir(exist_ok=True)
    joblib.dump(model, out / "model.joblib")  # the all-rows model
    meta = {"inputs": INPUTS, "target": TARGET, "all_rows": all_rows, "first_720_rows": observed}
    (out / "model_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"\nsaved the all-rows model to {out}/")


if __name__ == "__main__":
    main()
