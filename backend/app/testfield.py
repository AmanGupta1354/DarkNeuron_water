"""A made-up field for trying the controller. Unlike a recording, its soil answers the pump.

Weather follows the average recorded day, with a shower every fourth day. The soil dries hour by
hour, fastest in the afternoon, and gets wetter when it rains or when the pump has run. These are
not measurements; the drying and watering rates are assumptions chosen to show the loop.
"""
import math
import random
from datetime import datetime, timedelta

WARM_UP = 25  # hours played at once, so the forecast can start straight away
HOURS = WARM_UP + 480
START_SOIL = 545.0
WATER_PER_MINUTE = 2.0  # fall in the soil reading for each minute of pumping
RAIN_PER_HOUR = 22.0

# average recorded day, midnight first
TEMPERATURE = [25, 26, 26, 28, 30, 32, 35, 38, 40, 42, 44, 45, 45, 44, 44, 42, 40, 38, 35, 32, 30, 28, 26, 25]
HUMIDITY = [49, 49, 49, 49, 49, 48, 48, 47, 46, 46, 44, 44, 43, 43, 43, 43, 43, 44, 45, 45, 46, 47, 47, 48]


def step(hour: int, soil: float, pumped_minutes: float, now: datetime) -> dict:
    """The reading at `hour` hours into the test, given the soil an hour earlier and what was pumped."""
    end = now.replace(hour=3, minute=0, second=0, microsecond=0)  # the warm-up ends at 3 this morning
    t = end - timedelta(hours=WARM_UP - 1 - hour)
    rng = random.Random(7000 + hour)
    rain = int(62 <= hour % 96 < 66)
    drying = 1.5 + 6 * max(math.sin((t.hour - 7) / 24 * 2 * math.pi), 0)
    soil += -RAIN_PER_HOUR if rain else drying + rng.uniform(-1, 1)
    soil -= WATER_PER_MINUTE * pumped_minutes
    return {
        "timestamp": t,
        "soil_resistance": round(min(max(soil, 420.0), 720.0), 1),
        "temperature_C": round(TEMPERATURE[t.hour] - 6 * rain + rng.uniform(-0.5, 0.5), 1),
        "humidity_pct": round(HUMIDITY[t.hour] + 30 * rain + rng.uniform(-1, 1), 1),
        "rain_flag": rain,
    }
