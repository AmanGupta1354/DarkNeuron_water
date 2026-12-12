"""Feature engineering shared by training (Colab) and the backend, so they never drift."""
import numpy as np
import pandas as pd

RAW_FEATURES = ["soil_resistance", "temperature_C", "humidity_pct", "rain_flag"]
# The engineered columns below showed zero importance in training, so the model uses sensors only.
FEATURES = list(RAW_FEATURES)


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    ts = pd.to_datetime(out["timestamp"])
    t = out["temperature_C"]
    # Vapour-pressure deficit (Tetens): how strongly the air pulls water from plant and soil.
    out["vpd_kpa"] = 0.6108 * np.exp(17.27 * t / (t + 237.3)) * (1 - out["humidity_pct"] / 100)
    out["hour_sin"] = np.sin(2 * np.pi * ts.dt.hour / 24)
    out["hour_cos"] = np.cos(2 * np.pi * ts.dt.hour / 24)
    return out


# ---- soil forecasting: predict soil_resistance a few hours ahead ----
HORIZONS = [1, 3, 6]  # hours ahead
HISTORY_HOURS = 25  # consecutive hourly readings needed (now + 24 back)
FORECAST_FEATURES = [
    "soil_resistance", "soil_lag1", "soil_lag2", "soil_lag3", "soil_lag24",
    "soil_change1", "soil_change3", "soil_mean6", "temperature_C", "humidity_pct",
    "rain_flag", "vpd_kpa", "hour_sin", "hour_cos",
]


def add_forecast_features(df: pd.DataFrame) -> pd.DataFrame:
    """df must be consecutive hourly rows, oldest first."""
    out = add_features(df)
    soil = out["soil_resistance"]
    for k in (1, 2, 3, 24):
        out[f"soil_lag{k}"] = soil.shift(k)
    out["soil_change1"] = soil - soil.shift(1)
    out["soil_change3"] = soil - soil.shift(3)
    out["soil_mean6"] = soil.rolling(6).mean()
    return out
