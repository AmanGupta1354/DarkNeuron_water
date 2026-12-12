import json
import os
from datetime import datetime
from typing import Literal

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

from .agent import Controller
from .chat import reply, set_pause
from .database import Database
from .model import ROOT
from .store import Store

load_dotenv(ROOT / "backend" / ".env")

app = FastAPI(title="Smart Irrigation Agent")
ctl = Controller(Store(db=Database(os.getenv("IRRIGATION_DB") or ROOT / "data" / "irrigation.db")))


class Reading(BaseModel):
    soil_resistance: float = Field(ge=0, le=1023)
    temperature_C: float = Field(ge=-20, le=60)
    humidity_pct: float = Field(ge=0, le=100)
    rain_flag: Literal[0, 1]
    timestamp: datetime | None = None


class Thresholds(BaseModel):
    wet_below: float = Field(ge=0, le=1023)
    dry_above: float = Field(ge=0, le=1023)
    critical_above: float = Field(ge=0, le=1023)
    min_minutes: int = Field(ge=1, le=240)
    max_minutes: int = Field(ge=1, le=240)

    @model_validator(mode="after")
    def ordered(self):
        if not self.wet_below < self.dry_above <= self.critical_above:
            raise ValueError("need wet_below < dry_above <= critical_above")
        if self.min_minutes > self.max_minutes:
            raise ValueError("min_minutes must not exceed max_minutes")
        return self


class Pause(BaseModel):
    paused: bool


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[Message] = []


def state() -> dict:
    with ctl.store.lock:
        return {
            **ctl.store.snapshot(),
            "model": ctl.model.status(),
            "forecaster": ctl.forecaster.status(),
            "llm": bool(os.getenv("ANTHROPIC_API_KEY")),
        }


@app.get("/api/state")
def get_state():
    return state()


@app.post("/api/readings")
def post_reading(reading: Reading):
    data = reading.model_dump()
    if data["timestamp"] and data["timestamp"].tzinfo:
        data["timestamp"] = data["timestamp"].replace(tzinfo=None)
    ctl.ingest(data)
    return state()


@app.post("/api/replay/step")
def replay_step(hours: int = 1):
    path = ROOT / "data" / "irrigation_clean.csv"
    if not path.exists():
        raise HTTPException(409, "Run data/clean.py first.")
    hours = max(1, min(hours, 72))
    with ctl.store.lock:
        start = ctl.store.replay_index
        df = pd.read_csv(path, parse_dates=["timestamp"])
        rows = df.iloc[start : start + hours]
        if rows.empty:
            raise HTTPException(409, "End of the history. Start over to play it again.")
        for row in rows.to_dict("records"):
            ctl.ingest(
                {
                    "soil_resistance": float(row["soil_resistance"]),
                    "temperature_C": float(row["temperature_C"]),
                    "humidity_pct": float(row["humidity_pct"]),
                    "rain_flag": int(row["rain_flag"]),
                    "timestamp": row["timestamp"].to_pydatetime(),
                }
            )
        ctl.store.replay_index = start + len(rows)
        ctl.store.save()
    return state()


@app.post("/api/reset")
def reset():
    with ctl.store.lock:
        ctl.store.reset()
    return state()


@app.post("/api/pause")
def pause(body: Pause):
    set_pause(ctl, body.paused)
    return state()


@app.put("/api/settings")
def put_settings(body: Thresholds):
    with ctl.store.lock:
        for key, value in body.model_dump().items():
            setattr(ctl.store.settings, key, value)
        ctl.store.save()
    return state()


@app.get("/api/eda")
def eda():
    path = ROOT / "eda" / "summary.json"
    if not path.exists():
        raise HTTPException(409, "Run eda/run_eda.py first.")
    return json.loads(path.read_text())


@app.post("/api/chat")
def chat(body: Chat):
    return reply(ctl, body.message, [m.model_dump() for m in body.history])
