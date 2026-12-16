import json
import os
from datetime import datetime, timedelta
from typing import Literal

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

from . import testfield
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


class Pump(BaseModel):
    broken: bool


class Sensor(BaseModel):
    unplugged: bool


class Crop(BaseModel):
    crop: Literal["rice", "vegetables", "wheat", "millet"]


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


def play(rows: list[dict], responds: bool) -> None:
    for row in rows:
        ctl.ingest(
            {
                "soil_resistance": float(row["soil_resistance"]),
                "temperature_C": float(row["temperature_C"]),
                "humidity_pct": float(row["humidity_pct"]),
                "rain_flag": int(row["rain_flag"]),
                "timestamp": row["timestamp"],
            },
            responds=responds,
        )


def recorded() -> list[dict]:
    path = ROOT / "data" / "irrigation_clean.csv"
    if not path.exists():
        raise HTTPException(409, "Run data/clean.py first.")
    rows = pd.read_csv(path, parse_dates=["timestamp"]).to_dict("records")
    return [{**r, "timestamp": r["timestamp"].to_pydatetime()} for r in rows]


def play_test_hour() -> None:
    """Move the test field on one hour. Cycles started in the last hour have now pumped water."""
    store = ctl.store
    hour = store.replay_index
    if hour >= testfield.HOURS:
        raise HTTPException(409, "The test field has reached its end. Load it again.")
    if store.history:
        latest = datetime.fromisoformat(store.history[-1]["reading"]["timestamp"])
        now = latest - timedelta(hours=hour - testfield.WARM_UP)  # keep the day it was started
        pumped = 0 if store.pump_broken else sum(
            c.minutes for c in store.cycles
            if c.status in ("running", "done") and timedelta() <= latest - c.start < timedelta(hours=1))
    else:
        now, pumped = datetime.now(), 0
    row = testfield.step(hour, store.field_soil or testfield.START_SOIL, pumped, now)
    store.field_soil = row["soil_resistance"]
    store.replay_index = hour + 1
    play([{**row, "soil_resistance": 1023} if store.sensor_unplugged else row], responds=True)


@app.post("/api/replay/step")
def replay_step(hours: int = 1):
    hours = max(1, min(hours, 72))
    with ctl.store.lock:
        if ctl.store.source == "test":
            for _ in range(hours):
                play_test_hour()
        else:
            start = ctl.store.replay_index
            rows = recorded()[start : start + hours]
            if not rows:
                raise HTTPException(409, "No more readings. Start over to play again.")
            play(rows, responds=False)  # a recording cannot answer the pump
            ctl.store.replay_index = start + len(rows)
        ctl.store.save()
    return state()


@app.post("/api/test")
def start_test_field():
    """Clear the field and play a day of the test field."""
    with ctl.store.lock:
        ctl.store.reset()
        ctl.store.source = "test"
        for _ in range(testfield.WARM_UP):
            play_test_hour()
        ctl.store.save()
    return state()


def need_test_field() -> None:
    if ctl.store.source != "test":
        raise HTTPException(409, "Load the test field first.")


LOOK_AHEAD = 168  # hours a demonstration may skip forward while waiting for something to happen


@app.post("/api/test/fault")
def test_fault(body: Sensor | None = None):
    """Unplug the test field's soil probe, or plug it back in.

    Unplugging plays one hour, so the agent sees it at once. Plugging in plays on until the agent
    trusts the probe again.
    """
    unplugged = body.unplugged if body else True
    with ctl.store.lock:
        need_test_field()
        ctl.store.sensor_unplugged = unplugged
        hours = 1
        play_test_hour()
        while not unplugged and hours < 8 and not ctl.store.history[-1]["sensor"]["ok"]:
            play_test_hour()
            hours += 1
        ctl.store.save()
    return {**state(), "skipped": hours}


@app.post("/api/test/pump")
def test_pump(body: Pump):
    """Break or mend the test field's pump.

    A broken pump runs but no water reaches the soil. Nothing shows until the next watering has had
    time to soak in, so breaking it plays on until the agent has noticed.
    """
    with ctl.store.lock:
        need_test_field()
        ctl.store.pump_broken, ctl.store.pump_alert, hours = body.broken, None, 0
        if body.broken:
            ctl.store.manual_pause = ctl.store.sensor_unplugged = False
            while not ctl.store.pump_alert and hours < LOOK_AHEAD:
                play_test_hour()
                hours += 1
        ctl.store.save()
    return {**state(), "skipped": hours}


@app.post("/api/crop")
def put_crop(body: Crop):
    with ctl.store.lock:
        ctl.store.choose_crop(body.crop)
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


@app.get("/api/timer")
def timer_check():
    """What a fixed daily timer would have found at each hour, over the recorded month.

    Only rows with believable sensor readings (the first 720). It counts what the soil was like when
    the timer fired; it does not estimate litres, because the record cannot show how the soil would
    have answered different watering.
    """
    s = ctl.store.settings
    hours = [{"hour": h, "wet": 0, "moist": 0, "dry": 0} for h in range(24)]
    days, dry_days = set(), set()
    for r in recorded()[:720]:
        day, soil = r["timestamp"].date(), r["soil_resistance"]
        days.add(day)
        if soil >= s.dry_above and not r["rain_flag"]:
            kind = "dry"
            dry_days.add(day)
        else:
            kind = "wet" if r["rain_flag"] or soil <= s.wet_below else "moist"
        hours[r["timestamp"].hour][kind] += 1
    return {"days": len(days), "dry_days": len(dry_days), "hours": hours}


@app.post("/api/chat")
def chat(body: Chat):
    return reply(ctl, body.message, [m.model_dump() for m in body.history])
