"""Learn how fast a believable reading changes, then measure the check on every row.

    python train_sensor_check.py --data ../data/irrigation_clean.csv

Limits come from the first 576 rows. Rows 576-720 are held out to count false alarms and to
inject faults into. The rows after 720 carry no fault labels, so only the share flagged is reported.
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
from app.sensor import check  # noqa: E402

LEARN, OBSERVED = 576, 720
MARGIN = 1.5  # above the 99th percentile, so ordinary weather does not raise alarms
KEYS = ["soil_resistance", "temperature_C", "humidity_pct"]


def flags(rows: list[dict], limits: dict) -> np.ndarray:
    return np.array([check(rows[max(0, i - 6) : i + 1], limits) is not None for i in range(len(rows))])


def injected(rows: list[dict], limits: dict, kind: str) -> float:
    """Share of injected faults caught, one fault at a time."""
    caught, total = 0, 0
    for i in range(8, len(rows), 3):
        part = [dict(r) for r in rows[i - 8 : i + 1]]
        if kind == "unplugged":
            part[-1]["soil_resistance"] = 1023
        elif kind == "shorted":
            part[-1]["soil_resistance"] = 0
        elif kind == "spike of 200":
            part[-1]["soil_resistance"] += 200 if part[-1]["soil_resistance"] < 800 else -200
        elif kind == "spike of 60":
            part[-1]["soil_resistance"] += 60
        else:  # stuck
            for r in part[-6:]:
                r["soil_resistance"] = part[-6]["soil_resistance"]
        total += 1
        caught += check(part, limits) is not None
    return caught / total


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    args = ap.parse_args()
    df = pd.read_csv(args.data, parse_dates=["timestamp"])
    change = df[KEYS].iloc[:LEARN].diff().abs()
    limits = {k: round(float(change[k].quantile(0.99) * MARGIN), 1) for k in KEYS}
    rows = [{**r, "timestamp": r["timestamp"].to_pydatetime()} for r in df.to_dict("records")]
    all_flags = flags(rows, limits)
    result = {
        "limits": limits,
        "rows_checked": len(rows),
        "flagged_learning_rows": round(float(all_flags[:LEARN].mean()), 4),
        "false_alarms_held_out": round(float(all_flags[LEARN:OBSERVED].mean()), 4),
        "flagged_after_row_720": round(float(all_flags[OBSERVED:].mean()), 4),
        "injected_faults_caught": {
            k: round(injected(rows[LEARN:OBSERVED], limits, k), 3)
            for k in ("unplugged", "shorted", "spike of 200", "spike of 60", "stuck")
        },
        "trained_at": datetime.now().isoformat(timespec="seconds"),
    }
    (HERE / "artifacts").mkdir(exist_ok=True)
    (HERE / "artifacts" / "sensor_limits.json").write_text(json.dumps(result, indent=2))
    pct = lambda v: f"{100 * v:.1f}%"
    lines = [
        "# Sensor health check",
        "",
        "A statistical check, not a trained classifier: there are no labelled sensor faults in the data.",
        "",
        f"Largest believable change in one hour (1.5 x the 99th percentile of rows 1-{LEARN}):",
        f"soil {limits['soil_resistance']}, temperature {limits['temperature_C']} C, humidity {limits['humidity_pct']} points.",
        "",
        "| Measured on | Readings distrusted |",
        "|---|---|",
        f"| Rows 1-{LEARN} (used to set the limits) | {pct(result['flagged_learning_rows'])} |",
        f"| Rows {LEARN + 1}-{OBSERVED} (held out, false alarms) | {pct(result['false_alarms_held_out'])} |",
        f"| Rows {OBSERVED + 1}-{len(rows):,} | {pct(result['flagged_after_row_720'])} |",
        "",
        "Faults injected into the held-out rows:",
        "",
        "| Fault | Caught |",
        "|---|---|",
        *[f"| {k} | {pct(v)} |" for k, v in result["injected_faults_caught"].items()],
        "",
        "Limits: a fault smaller than the hourly limit, or a slow drift, is not caught. The rows after 720",
        "do not behave like a physical soil probe, but the file does not say why.",
    ]
    (HERE / "reports" / "SENSOR_REPORT.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
