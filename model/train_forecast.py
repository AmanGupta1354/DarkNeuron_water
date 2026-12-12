"""Soil-moisture forecast: predict soil_resistance 1, 3 and 6 hours ahead.

    python train_forecast.py --data ../data/irrigation_clean.csv

Uses the observed rows only: forecasting needs a continuous sensor series, and after row 720
the values jump at random (the script measures this and reports it).
The model learns the *change* from the current reading.
"""
import argparse
import json
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from features import FORECAST_FEATURES, HORIZONS, add_forecast_features


def candidates() -> dict:
    return {
        "ridge_regression": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "random_forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=42, n_jobs=-1),
        "hist_gradient_boosting": HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, random_state=42),
    }


def errors(truth, pred) -> dict:
    return {
        "mae": round(float(mean_absolute_error(truth, pred)), 2),
        "rmse": round(float(mean_squared_error(truth, pred) ** 0.5), 2),
        "r2": round(float(r2_score(truth, pred)), 3),
    }


def run(df: pd.DataFrame, horizon: int):
    data = add_forecast_features(df)
    data["target"] = data.soil_resistance.shift(-horizon)
    data["yesterday"] = data.soil_resistance.shift(24 - horizon)
    data = data.dropna(subset=FORECAST_FEATURES + ["target", "yesterday"])
    i, j = int(len(data) * 0.70), int(len(data) * 0.85)
    parts = data.iloc[:i], data.iloc[i:j], data.iloc[j:]
    train, val, test = parts

    def fit(name, part):
        model = candidates()[name]
        return model.fit(part[FORECAST_FEATURES], part.target - part.soil_resistance)

    def predict(model, part):
        return part.soil_resistance + model.predict(part[FORECAST_FEATURES])

    val_mae = {n: errors(val.target, predict(fit(n, train), val))["mae"] for n in candidates()}
    best = min(val_mae, key=val_mae.get)
    model = fit(best, data.iloc[:j])
    pred = predict(model, test)
    result = {
        "algorithm": best,
        "validation_mae": val_mae,
        "test": errors(test.target, pred),
        "baseline_no_change": errors(test.target, test.soil_resistance),
        "baseline_same_hour_yesterday": errors(test.target, test.yesterday),
        "rows": {"train": len(train), "validation": len(val), "test": len(test)},
    }
    return model, result, test, pred


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="irrigation_clean.csv")
    ap.add_argument("--out", default="artifacts")
    args = ap.parse_args()

    df = pd.read_csv(args.data, parse_dates=["timestamp"])
    observed = df[df.label_source == "observed"]
    out, reports = Path(args.out), Path(__file__).parent / "reports"
    out.mkdir(exist_ok=True)
    reports.mkdir(exist_ok=True)

    models, meta = {}, {"features": FORECAST_FEATURES, "horizons": {}}
    fig, axes = plt.subplots(len(HORIZONS), 1, figsize=(10, 8), sharex=True)
    for ax, h in zip(axes, HORIZONS):
        models[h], result, test, pred = run(observed, h)
        meta["horizons"][str(h)] = result
        ax.plot(test.timestamp, test.target, color="black", lw=1.2, label="actual")
        ax.plot(test.timestamp, pred, color="#1f8a66", lw=1.2, label="forecast")
        ax.plot(test.timestamp, test.soil_resistance, color="#b9b9b9", lw=1, label="no-change baseline")
        ax.set_title(f"{h} h ahead: MAE {result['test']['mae']} (no change: {result['baseline_no_change']['mae']})")
        print(f"+{h}h {result['algorithm']:24s} test {result['test']}")
        print(f"      no change {result['baseline_no_change']} | yesterday {result['baseline_same_hour_yesterday']}")
    axes[0].legend()
    plt.tight_layout()
    plt.savefig(reports / "forecast_test.png", dpi=120)
    plt.close()

    _, noise, _, _ = run(df[df.label_source == "rule"], 1)
    meta["noise_rows_check"] = noise["test"]
    print(f"for comparison, +1h on the rows after 720: {noise['test']}")

    joblib.dump(models, out / "forecaster.joblib")
    (out / "forecast_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"saved to {out}/")


if __name__ == "__main__":
    main()
