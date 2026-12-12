"""Made-up readings for trying the app: five hourly days with dawn-dry soil and one shower.

Not measurements. The daily rise and fall copies the average day in the first 720 recorded rows,
so the forecast sees the kind of pattern it was trained on.
"""
import random
from datetime import datetime, timedelta

WARM_UP = 25  # hours loaded at once, so the forecast can start straight away
HOURS = WARM_UP + 96

# average recorded day, midnight first
SOIL = [522, 533, 551, 562, 572, 579, 581, 577, 573, 567, 551, 539,
        520, 502, 488, 479, 465, 470, 466, 463, 467, 476, 487, 505]
TEMPERATURE = [25, 26, 26, 28, 30, 32, 35, 38, 40, 42, 44, 45, 45, 44, 44, 42, 40, 38, 35, 32, 30, 28, 26, 25]
HUMIDITY = [49, 49, 49, 49, 49, 48, 48, 47, 46, 46, 44, 44, 43, 43, 43, 43, 43, 44, 45, 45, 46, 47, 47, 48]
DRIER = [2, 6, 12, 16, -18, 20]  # how much drier than average each day runs


def readings(now: datetime | None = None) -> list[dict]:
    """The last warm-up reading falls at 3 this morning, as the soil is drying out."""
    end = (now or datetime.now()).replace(hour=3, minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=WARM_UP - 1)
    rng = random.Random(7)
    out = []
    for i in range(HOURS):
        t = start + timedelta(hours=i)
        day = (t.date() - start.date()).days
        # ease from one day's level to the next, so midnight has no step
        level = DRIER[day % 6] + (DRIER[(day + 1) % 6] - DRIER[day % 6]) * t.hour / 24
        rain = int(62 <= i < 66)  # one shower
        out.append(
            {
                "timestamp": t,
                "soil_resistance": round(SOIL[t.hour] + level + rng.uniform(-4, 4) - (45 if rain else 0), 1),
                "temperature_C": round(TEMPERATURE[t.hour] - 6 * rain + rng.uniform(-0.5, 0.5), 1),
                "humidity_pct": round(HUMIDITY[t.hour] + 30 * rain + rng.uniform(-1, 1), 1),
                "rain_flag": rain,
            }
        )
    return out
