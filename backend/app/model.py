"""Loads the Colab-trained model if present. The agent works without it."""
import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "model" / "artifacts"
sys.path.insert(0, str(ROOT / "model"))
from features import (  # noqa: E402
    FEATURES,
    FORECAST_FEATURES,
    HISTORY_HOURS,
    add_features,
    add_forecast_features,
)

MAX_TYPICAL_JUMP = 40  # median hourly change above this means the series is too erratic to forecast


class IrrigationModel:
    def __init__(self, folder: Path = ARTIFACTS):
        self.folder = folder
        self.pipeline = None
        self.meta: dict = {}
        self.error: str | None = None
        model_file, meta_file = folder / "irrigation_model.joblib", folder / "model_meta.json"
        if not (model_file.exists() and meta_file.exists()):
            return
        try:
            self.meta = json.loads(meta_file.read_text())
            self.pipeline = joblib.load(model_file)  # pickle: only load files you trained yourself
        except Exception as exc:  # a bad artifact must not stop irrigation control
            self.pipeline, self.error = None, f"{type(exc).__name__}: {exc}"

    @property
    def usable(self) -> bool:
        return self.pipeline is not None and bool(self.meta.get("usable"))

    def status(self) -> dict:
        if self.error:
            state = "load_error"
        elif self.pipeline is None:
            state = "not_trained"
        else:
            state = "active" if self.usable else "rejected_by_quality_gate"
        return {"state": state, "error": self.error, **self.meta}

    def probability(self, reading: dict) -> float | None:
        if not self.usable:
            return None
        row = {**reading, "timestamp": reading.get("timestamp") or datetime.now()}
        x = add_features(pd.DataFrame([row]))[FEATURES]
        return float(self.pipeline.predict_proba(x)[0, 1])


class Forecaster:
    """Soil resistance 1, 3 and 6 hours ahead, from the last 25 hourly readings."""

    def __init__(self, folder: Path = ARTIFACTS):
        self.models, self.meta, self.error = {}, {}, None
        model_file, meta_file = folder / "forecaster.joblib", folder / "forecast_meta.json"
        if not (model_file.exists() and meta_file.exists()):
            return
        try:
            self.meta = json.loads(meta_file.read_text())
            self.models = joblib.load(model_file)  # pickle: only load files you trained yourself
        except Exception as exc:  # a bad artifact must not stop irrigation control
            self.models, self.error = {}, f"{type(exc).__name__}: {exc}"

    def status(self) -> dict:
        state = "load_error" if self.error else "active" if self.models else "not_trained"
        return {"state": state, "error": self.error, "horizons": self.meta.get("horizons", {})}

    def forecast(self, readings: list[dict]) -> tuple[list[dict], str]:
        """readings: oldest first, newest is the current one. Returns (forecast, note)."""
        if not self.models:
            return [], "forecaster not trained"
        recent = readings[-HISTORY_HOURS:]
        if len(recent) < HISTORY_HOURS:
            return [], f"needs {HISTORY_HOURS} hourly readings, has {len(recent)}"
        df = pd.DataFrame(recent)
        df["timestamp"] = pd.to_datetime(df["timestamp"], format="ISO8601")
        if not (df["timestamp"].diff().dropna() == pd.Timedelta(hours=1)).all():
            return [], "readings are not consecutive hours"
        if df["soil_resistance"].diff().abs().median() > MAX_TYPICAL_JUMP:
            return [], "readings are too erratic to forecast"
        row = add_forecast_features(df).iloc[[-1]]
        now = float(row["soil_resistance"].iloc[0])
        out = [
            {"hours": h, "soil_resistance": round(now + float(m.predict(row[FORECAST_FEATURES])[0]), 1)}
            for h, m in sorted(self.models.items())
        ]
        return out, "ok"
