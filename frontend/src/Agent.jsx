// The agent shown at work: what it checked, what it predicted and what it decided, in order.
import { useEffect, useState } from "react";
import { calm } from "./points.jsx";
import { air, clock, fault, heat, outlook, soil, when } from "./farm.js";

function steps({ latest, settings, cycles, manual_pause }) {
  const r = latest.reading;
  const broken = fault(latest);
  const held = manual_pause ? "You stopped the pump, so it stays off."
    : broken ? "The sensor is not to be trusted, so the pump stays off."
    : r.rain_flag ? "It is raining, so the pump stays off."
    : latest.action === "PAUSE" ? "The soil is wet enough, so the pump stays off."
    : null;
  const next = cycles.find((c) => c.status === "running") ?? cycles.find((c) => c.status === "scheduled");
  const plan = !next ? "" : next.status === "running" ? `Watering now for ${next.minutes} minutes.`
    : `Water ${when(next.start, r.timestamp)} for ${next.minutes} minutes.`;

  const predicted = latest.probability;
  const water = held ? "Not needed to check."
    : r.soil_resistance >= settings.dry_above ? "Yes. The soil is already dry."
    : predicted === null ? "Going by the soil level alone."
    : predicted >= 0.5 ? "Yes. The soil will need water."
    : "No, not yet.";
  const ahead = held ? "Not needed to check."
    : latest.forecast.length ? outlook(r.soil_resistance, latest.forecast, settings)
    : "Needs a full day of readings first.";
  const decision = broken ? "Keep the pump off and check the sensor."
    : held ? "Keep the pump off."
    : latest.action === "MONITOR" ? "No watering needed. Keep watching."
    : plan || "Keep watching.";

  return [
    ["Reads the field", `Soil ${broken ? "unclear" : soil(r.soil_resistance, settings).word.toLowerCase()}, ${heat(r.temperature_C).toLowerCase()} at ${r.temperature_C.toFixed(0)}°, ${air(r.humidity_pct).toLowerCase()} air, ${r.rain_flag ? "raining" : "no rain"}.`],
    ["Checks the sensor", broken ?? "The reading is believable."],
    ["Checks safety", held ?? "No rain and the soil is not too wet. Carry on."],
    ["Predicts watering", water],
    ["Looks ahead", ahead],
    ["Decides", decision],
  ];
}

export default function Agent({ state }) {
  const { latest } = state;
  const key = `${latest?.reading.timestamp}${state.manual_pause}`;
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (calm()) return setShown(6);
    setShown(0);
    let n = 0;
    const id = setInterval(() => {
      setShown(++n);
      if (n === 6) clearInterval(id);
    }, 140); // quick enough to finish before the next reading during playback
    return () => clearInterval(id);
  }, [key]);

  if (!latest) return null;
  return (
    <div className="agent">
      <h2>Your field agent, {clock(latest.reading.timestamp)}</h2>
      <ol>
        {steps(state).map(([title, text], i) => (
          <li key={title} className={i < shown ? "done" : ""}>
            <h3>{title}</h3>
            <p>{i < shown ? text : "…"}</p>
          </li>
        ))}
      </ol>
    </div>
  );
}
