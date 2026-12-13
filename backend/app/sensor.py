"""Can this reading be believed? Checked before the agent decides anything.

A soil probe in the ground changes slowly. A reading is distrusted when it sits at the end of the
scale (probe unplugged or shorted), jumps further in an hour than it did in the recorded first
month, or repeats unchanged for hours. The jump limits come from model/train_sensor_check.py.
"""
import json
from datetime import datetime
from pathlib import Path

DEFAULT_LIMITS = {"soil_resistance": 90.0, "temperature_C": 8.0, "humidity_pct": 8.0}
ENDS = (5, 1018)  # a 10-bit probe reads about 0 when shorted and 1023 when disconnected
STUCK_HOURS = 6
CALM_NEEDED = 3  # hourly changes that must be normal before a probe is trusted again
MAX_GAP_HOURS = 1.5  # readings further apart than this cannot be compared

NAMES = {"soil_resistance": "soil reading", "temperature_C": "temperature", "humidity_pct": "air humidity"}


def load_limits(folder: Path) -> dict:
    path = folder / "sensor_limits.json"
    try:
        return {**DEFAULT_LIMITS, **json.loads(path.read_text())["limits"]}
    except (OSError, ValueError, KeyError):
        return dict(DEFAULT_LIMITS)


def _time(r: dict) -> datetime:
    t = r["timestamp"]
    return datetime.fromisoformat(t) if isinstance(t, str) else t


def _jump(before: dict, after: dict, limits: dict) -> str | None:
    hours = (_time(after) - _time(before)).total_seconds() / 3600
    if not 0 < hours <= MAX_GAP_HOURS:
        return None
    rain = before["rain_flag"] or after["rain_flag"]
    watered = after.get("watered")
    for key, limit in limits.items():
        change = after[key] - before[key]
        # rain really does cool the air, raise humidity and wet the soil quickly
        if rain and (key != "soil_resistance" or change < 0):
            continue
        if watered and key == "soil_resistance" and change < 0:
            continue
        if abs(change) > limit:
            return f"The {NAMES[key]} jumped too suddenly to be real."
    return None


def check(readings: list[dict], limits: dict) -> str | None:
    """readings: oldest first, the current one last. Returns what is wrong, or None."""
    soil = readings[-1]["soil_resistance"]
    if not ENDS[0] < soil < ENDS[1]:
        return "The soil sensor looks unplugged or shorted."
    recent = readings[-STUCK_HOURS:]
    if (len(recent) == STUCK_HOURS and len({r["soil_resistance"] for r in recent}) == 1
            and 0 < (_time(recent[-1]) - _time(recent[0])).total_seconds() / 3600 <= STUCK_HOURS):
        return "The soil sensor has not changed for hours. It may be stuck."
    window = readings[-(CALM_NEEDED + 1):]
    for before, after in reversed(list(zip(window, window[1:]))):
        problem = _jump(before, after, limits)
        if problem:
            return problem if after is readings[-1] else "Waiting for the sensor to settle after a sudden jump."
    return None
