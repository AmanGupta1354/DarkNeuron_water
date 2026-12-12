"""Raw XLSX -> data/irrigation_clean.csv (all rows and columns). The raw file is never modified.

pump_predicted and predicted_confidence are another model's outputs: kept in the file, but not
used by the app's model (a live sensor reading does not have them).

The pump column is only consistent with the sensors in the first 720 rows. There it follows
a threshold rule exactly; that rule is learned from those rows and applied to the rest.
  pump_actual  original value from the file, kept for reference
  pump_label   training target
  label_source "observed" (from the file) or "rule" (derived here)
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
from features import RAW_FEATURES, add_features  # noqa: E402

RAW = ROOT / "smart irrigation dataset.xlsx"
OUT = ROOT / "data" / "irrigation_clean.csv"
OBSERVED_ROWS = 720


def fix_timestamps(raw: pd.Series) -> tuple[pd.Series, int]:
    """Day and month were swapped on rows with day <= 12. Rebuild the hourly series
    and fail loudly if any row is not explained by 'correct' or 'swapped'."""
    expected = pd.Series(pd.date_range("2023-03-01", periods=len(raw), freq="h"), index=raw.index)
    ok = raw == expected
    swapped = (
        (raw.dt.year == expected.dt.year)
        & (raw.dt.month == expected.dt.day)
        & (raw.dt.day == expected.dt.month)
        & (raw.dt.hour == expected.dt.hour)
    )
    bad = ~(ok | swapped)
    if bad.any():
        raise ValueError(f"{bad.sum()} timestamps are not explained by a day/month swap")
    return expected, int((~ok).sum())


def pump_rule(df: pd.DataFrame, threshold: float) -> pd.Series:
    return ((df.soil_resistance > threshold) & (df.rain_flag == 0)).astype(int)


def learn_threshold(observed: pd.DataFrame) -> float:
    off_dry = observed[(observed.pump_actual == 0) & (observed.rain_flag == 0)]
    threshold = float(off_dry.soil_resistance.max())
    if (pump_rule(observed, threshold) != observed.pump_actual).any():
        raise ValueError("observed rows no longer follow a single threshold rule; re-run the EDA")
    return threshold


def main() -> None:
    df = pd.read_excel(RAW)
    df["timestamp"], n_fixed = fix_timestamps(df["timestamp"])
    assert not df[RAW_FEATURES + ["pump_actual"]].isna().any().any()

    threshold = learn_threshold(df.iloc[:OBSERVED_ROWS])
    observed = df.index < OBSERVED_ROWS
    df["pump_label"] = df.pump_actual.where(observed, pump_rule(df, threshold))
    df["label_source"] = pd.Series("rule", index=df.index).mask(observed, "observed")

    add_features(df).round(4).to_csv(OUT, index=False)
    print(
        f"{len(df)} rows -> {OUT.name}; timestamps repaired: {n_fixed}; threshold {threshold:g}; "
        f"labels changed: {int((df.pump_label != df.pump_actual).sum())}"
    )


if __name__ == "__main__":
    main()
