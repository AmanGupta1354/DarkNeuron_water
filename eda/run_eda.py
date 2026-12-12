"""Full EDA on all rows. Writes EDA_REPORT.md, summary.json and figures/.
The only model fitted is a throwaway depth-3 tree used to expose the labelling logic."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.tree import DecisionTreeClassifier, export_text

ROOT = Path(__file__).resolve().parents[1]
EDA = ROOT / "eda"
NUM = ["soil_resistance", "temperature_C", "humidity_pct"]
FEATS = NUM + ["rain_flag"]
GREEN, GREY = "#1f8a66", "#b9b9b9"


def save(name: str) -> None:
    plt.tight_layout()
    plt.savefig(EDA / "figures" / name, dpi=120)
    plt.close()


def table(header: list, rows: list) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(c) for c in line) + " |" for line in lines)


def run_lengths(y: pd.Series) -> pd.Series:
    return y.groupby((y != y.shift()).cumsum()).size()


def soil_rates(df: pd.DataFrame, col: str) -> pd.Series:
    return df.groupby(pd.cut(df.soil_resistance, range(400, 801, 40), include_lowest=True), observed=True)[col].mean()


def bars(rates: pd.Series) -> list:
    return [{"label": f"{int(max(i.left, 400))}", "value": round(float(v), 4)} for i, v in rates.items()]


def main() -> None:
    raw = pd.read_excel(ROOT / "smart irrigation dataset.xlsx")
    df = pd.read_csv(ROOT / "data" / "irrigation_clean.csv", parse_dates=["timestamp"])
    y = df.pump_label
    observed = df[df.label_source == "observed"]
    derived = df[df.label_source == "rule"]
    threshold = float(observed[(observed.pump_actual == 0) & (observed.rain_flag == 0)].soil_resistance.max())

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.2))
    for ax, col in zip(axes, NUM):
        ax.hist(df[col], bins=50, color=GREEN)
        ax.set_title(col)
    save("distributions.png")

    plt.figure(figsize=(8, 3.2))
    plt.boxplot([(df[c] - df[c].mean()) / df[c].std() for c in NUM])
    plt.xticks([1, 2, 3], NUM)
    plt.title("outliers (standardised)")
    save("outliers.png")

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.4), sharey=True)
    for ax, col, title in ((axes[0], "pump_actual", "original label"), (axes[1], "pump_label", "final label")):
        rates = soil_rates(df, col)
        ax.bar(range(len(rates)), rates, color=GREEN)
        ax.set_xticks(range(len(rates)), [b["label"] for b in bars(rates)])
        ax.set_title(f"all rows: pump ON rate by soil ({title})")
    save("label_before_after.png")

    season = df.timestamp.dt.month.map(lambda m: ("winter", "spring", "summer", "autumn")[(m % 12) // 3])
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.2), sharey=True)
    for ax, (title, key) in zip(axes, (("hour", df.timestamp.dt.hour), ("month", df.timestamp.dt.month), ("season", season))):
        rate = y.groupby(key).mean()
        ax.bar([str(i) for i in rate.index], rate, color=GREEN)
        ax.set_ylim(0, 1)
        ax.set_title(f"pump ON rate by {title}")
        if title == "hour":
            ax.set_xticks(range(0, 24, 3))
    save("pump_by_time.png")

    plt.figure(figsize=(8, 3.2))
    for state, color in ((0, GREY), (1, GREEN)):
        plt.hist(df.soil_resistance[y == state], bins=50, alpha=0.75, color=color, label=f"pump {state}")
    plt.axvline(threshold, color="black", ls="--")
    plt.legend()
    plt.title("soil_resistance by pump state")
    save("soil_by_pump.png")

    fig, axes = plt.subplots(2, 3, figsize=(13, 6.4))
    for row, (name, part) in zip(axes, (("first 720", observed), ("other rows", derived))):
        soil = part.soil_resistance
        row[0].hist(run_lengths(part.pump_label).clip(upper=24), bins=range(1, 26), color=GREEN)
        row[0].set_title(f"{name}: pump ON/OFF run length (h)")
        row[1].bar(range(1, 49), [soil.autocorr(k) for k in range(1, 49)], color=GREEN)
        row[1].set_ylim(-1, 1)
        row[1].set_title(f"{name}: soil autocorrelation by lag (h)")
        row[2].scatter(soil.shift(1), soil, s=2, color=GREEN)
        row[2].set_title(f"{name}: soil now vs 1 h earlier")
    save("runs_and_lags.png")

    corr = df[FEATS + ["pump_label"]].corr()
    plt.figure(figsize=(6, 5))
    plt.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    plt.xticks(range(len(corr)), corr.columns, rotation=45, ha="right")
    plt.yticks(range(len(corr)), corr.columns)
    for i in range(len(corr)):
        for j in range(len(corr)):
            plt.text(j, i, f"{corr.iat[i, j]:.2f}", ha="center", va="center", fontsize=8)
    plt.colorbar()
    save("correlation.png")

    def mi(col: str) -> list:
        values = mutual_info_classif(df[FEATS], df[col], discrete_features=[False, False, False, True], random_state=0)
        return [round(float(v), 3) for v in values]

    mi_old, mi_new = mi("pump_actual"), mi("pump_label")
    signal = table(
        ["feature", "corr. original", "corr. final", "mutual info original", "mutual info final"],
        [
            [c, round(float(df[c].corr(df.pump_actual)), 3), round(float(corr.loc[c, "pump_label"]), 3), mi_old[k], mi_new[k]]
            for k, c in enumerate(FEATS)
        ],
    )

    sanity_rows = []
    for c in NUM:
        q1, q3 = df[c].quantile([0.25, 0.75])
        n_out = int(((df[c] < q1 - 1.5 * (q3 - q1)) | (df[c] > q3 + 1.5 * (q3 - q1))).sum())
        s = df[c]
        sanity_rows.append([c, s.min(), s.median(), s.max(), round(s.mean(), 2), round(s.std(), 2), n_out])
    sanity = table(["sensor", "min", "median", "max", "mean", "std", "outliers (1.5 IQR)"], sanity_rows)

    cross = pd.crosstab(df.rain_flag, y)
    rain = table(["rain_flag", "pump OFF", "pump ON"], [[i, cross.loc[i, 0], cross.loc[i, 1]] for i in (0, 1)])

    runs = run_lengths(y)
    cut, test_start = int(len(df) * 0.7), int(len(df) * 0.85)
    tree = DecisionTreeClassifier(max_depth=3, random_state=0).fit(df[FEATS].iloc[:cut], y.iloc[:cut])
    pred, truth = tree.predict(df[FEATS].iloc[test_start:]), y.iloc[test_start:]

    baseline_rows = []
    majority = pd.Series(int(y.iloc[:cut].mean() >= 0.5), index=df.index)
    old_model = raw.pump_predicted
    for name, guess in (("always majority class", majority), ("old pump_predicted", old_model)):
        for part_name, part in (("first 720", observed), ("other rows", derived)):
            g = guess.loc[part.index]
            baseline_rows.append(
                [name, part_name]
                + [
                    f"{fn(part[col], g):.3f}"
                    for col in ("pump_actual", "pump_label")
                    for fn in (f1_score, recall_score, accuracy_score)
                ]
            )
    baselines = table(
        ["baseline", "rows", "F1 (orig)", "recall (orig)", "acc (orig)", "F1 (final)", "recall (final)", "acc (final)"],
        baseline_rows,
    )

    changed = int((df.pump_label != df.pump_actual).sum())
    summary = {
        "rows": len(df),
        "observed_rows": len(observed),
        "rule_rows": len(derived),
        "labels_changed": changed,
        "timestamps_repaired": int((raw.timestamp != df.timestamp).sum()),
        "threshold": threshold,
        "original_agreement_elsewhere": round(
            float((((derived.soil_resistance > threshold) & (derived.rain_flag == 0)).astype(int) == derived.pump_actual).mean()), 3
        ),
        "pump_on_rate": round(float(y.mean()), 3),
        "pump_rate_by_soil_original": bars(soil_rates(df, "pump_actual")),
        "pump_rate_by_soil": bars(soil_rates(df, "pump_label")),
        "pump_rate_by_hour": [
            {"label": str(h), "value": round(float(v), 4)} for h, v in y.groupby(df.timestamp.dt.hour).mean().items()
        ],
    }
    (EDA / "summary.json").write_text(json.dumps(summary, indent=2))

    report = f"""# EDA report: smart irrigation dataset (all rows)

Generated by `eda/run_eda.py`.

## Overview
- {len(df):,} hourly rows, {df.timestamp.min()} to {df.timestamp.max()}
- Missing values: {int(raw.isna().sum().sum())}. Fully duplicated rows: {int(raw.duplicated().sum())}
- Pump ON rate (final label): {y.mean():.1%}

## What was fixed

{table(["problem", "evidence", "action"], [
    ["Day and month swapped", f"{summary['timestamps_repaired']:,} rows", "Repaired; continuous hourly series"],
    ["Target leakage", "pump_predicted nearly equals pump_actual", "Kept in the CSV; not an input of the app model"],
    ["Pump label inconsistent after row 720", f"matches the rule on only {summary['original_agreement_elsewhere']:.0%} of them", f"Relabelled; {changed:,} values changed"],
])}

## The relabelling, stated plainly
The first {len(observed)} rows follow one rule exactly: pump ON when
`soil_resistance > {threshold:g}` and no rain. That rule now sets `pump_label` for the other
{len(derived):,} rows. `pump_actual` keeps the original value and `label_source` says which
rows are `observed` and which are `rule`.

**These {len(derived):,} labels are derived, not measured.** A model trained on them learns this
rule across a wider range of readings. It does not learn anything new about crops or water.

![before and after](figures/label_before_after.png)

## Sensor sanity

{sanity}

After row 720 soil and humidity are spread evenly over 400-800 and 30-90, which suggests
generated values.

![distributions](figures/distributions.png)

![outliers](figures/outliers.png)

## Pump by hour, month and season

![pump by time](figures/pump_by_time.png)

The rule uses soil and rain only, so time of day and season have almost no effect.

## Soil resistance by pump state

![soil by pump](figures/soil_by_pump.png)

## Run lengths, autocorrelation and lags

All rows: mean run {runs.mean():.1f} h, median {runs.median():.0f} h, longest {runs.max()} h.

![runs and lags](figures/runs_and_lags.png)

Relabelling does not change the sensor values. After row 720 they still jump at random from
hour to hour, so the pump still flips often there. Do not use these rows for forecasting
(predicting the next hour from the past).

## Rain against pump

{rain}

## Signal: correlation and mutual information

{signal}

![correlation](figures/correlation.png)

## Depth-3 decision tree
Fitted on the first 70%, scored on the last 15%: F1 {f1_score(truth, pred):.3f},
recall {recall_score(truth, pred):.3f}.

```
{export_text(tree, feature_names=FEATS)}```

The tree finds the labelling rule, as it should.

## Baselines

{baselines}

`orig` scores against the file's label, `final` against `pump_label`. The old
`pump_predicted` copies the original label, so it is not a fair baseline.

## Plan for training
- Keep the last 20% of the observed rows out of training as a check on real labels.
- Split the remaining rows by time, 70 / 15 / 15, no shuffling; `TimeSeriesSplit` for CV.
- Metrics: F1 and recall on pump ON, plus ROC AUC.
"""
    (EDA / "EDA_REPORT.md").write_text(report)
    print(f"wrote EDA_REPORT.md, summary.json, 8 figures; labels changed {changed}")


if __name__ == "__main__":
    main()
