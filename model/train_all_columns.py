"""Experiment: every row and every column of the file, target = the file's own pump_actual.

    python train_all_columns.py --data ../data/irrigation_clean.csv

The app cannot use this model: pump_predicted and predicted_confidence do not exist for a new
sensor reading. It is saved to artifacts_all_columns/ so the app's model is not overwritten.
"""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.base import clone

from train_colab import build_candidates, score

TARGET = "pump_actual"
SENSORS = ["soil_resistance", "temperature_C", "humidity_pct", "rain_flag"]
FROM_TIME = ["year", "month", "day", "hour"]
ALL_INPUTS = FROM_TIME + SENSORS + ["pump_predicted", "predicted_confidence"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="irrigation_clean.csv")
    ap.add_argument("--out", default="artifacts_all_columns")
    args = ap.parse_args()

    df = pd.read_csv(args.data, parse_dates=["timestamp"])
    for part in FROM_TIME:
        df[part] = getattr(df.timestamp.dt, part)
    y = df[TARGET]
    i, j = int(len(df) * 0.70), int(len(df) * 0.85)
    print(f"{len(df)} rows; inputs: {ALL_INPUTS}; target: {TARGET}")

    val_f1, pipes = {}, {}
    for name, (pipe, grid) in build_candidates().items():
        # middle value of each grid: enough for a comparison
        pipe.set_params(**{k: v[len(v) // 2] for k, v in grid.items()})
        pipe.fit(df[ALL_INPUTS].iloc[:i], y.iloc[:i])
        val_f1[name] = score(y.iloc[i:j], pipe.predict(df[ALL_INPUTS].iloc[i:j]))["f1"]
        pipes[name] = pipe
        print(f"  {name:24s} validation F1 {val_f1[name]}")
    best_name = max(val_f1, key=val_f1.get)

    results = {}
    for label, inputs in (
        ("all columns", ALL_INPUTS),
        ("without pump_predicted", [c for c in ALL_INPUTS if c != "pump_predicted"]),
    ):
        model = clone(pipes[best_name]).fit(df[inputs].iloc[:j], y.iloc[:j])
        proba = model.predict_proba(df[inputs].iloc[j:])[:, 1]
        results[label] = score(y.iloc[j:], (proba >= 0.5).astype(int), proba)
        print(f"test, {label:24s} {results[label]}")

    final = clone(pipes[best_name]).fit(df[ALL_INPUTS], y)  # every row
    out = Path(args.out)
    out.mkdir(exist_ok=True)
    joblib.dump(final, out / "model.joblib")
    meta = {"algorithm": best_name, "target": TARGET, "inputs": ALL_INPUTS, "rows_fitted": len(df), "test": results}
    (out / "model_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"selected {best_name}; refitted on all {len(df)} rows; saved to {out}/")


if __name__ == "__main__":
    main()
