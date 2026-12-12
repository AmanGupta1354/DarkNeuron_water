// The four sensor values, each placed on its own scale with a plain-language reading.
import { clamp } from "./points.jsx";

const pct = (v, lo, hi) => `${clamp((v - lo) / (hi - lo)) * 100}%`;

function Scale({ value, lo, hi, marks = [], ends }) {
  return (
    <div className="gauge" aria-hidden="true">
      <div className="track">
        {marks.map((m) => <i key={m} className="mark" style={{ left: pct(m, lo, hi) }} />)}
        <b className="needle" style={{ left: pct(value, lo, hi) }} />
      </div>
      <div className="ends"><span>{ends[0]}</span><span>{ends[1]}</span></div>
    </div>
  );
}

function soilWords(v, s) {
  if (v < s.wet_below) return "Wet. No water needed.";
  if (v < s.dry_above) return `Moist. Dry starts at ${s.dry_above}.`;
  if (v < s.critical_above) return "Dry. Water in the next cool hours.";
  return "Very dry. Water now.";
}

export default function Readouts({ reading: r, previous, settings }) {
  const change = previous ? Math.round(r.soil_resistance - previous.soil_resistance) : 0;
  return (
    <div className="readouts">
      <div className="readout soil">
        <h3>Soil resistance</h3>
        <p className="value">{r.soil_resistance.toFixed(0)}</p>
        <Scale value={r.soil_resistance} lo={400} hi={700} ends={["Wetter", "Drier"]}
          marks={[settings.wet_below, settings.dry_above, settings.critical_above]} />
        <p>
          {soilWords(r.soil_resistance, settings)}
          {change !== 0 && ` ${change > 0 ? "Up" : "Down"} ${Math.abs(change)} since the last reading.`}
        </p>
      </div>
      <div className="readout">
        <h3>Temperature</h3>
        <p className="value">{r.temperature_C.toFixed(1)}<small> °C</small></p>
        <Scale value={r.temperature_C} lo={0} hi={50} ends={["0", "50"]} />
        <p>{r.temperature_C < 18 ? "Cool" : r.temperature_C < 30 ? "Mild" : "Hot, so water evaporates faster"}</p>
      </div>
      <div className="readout">
        <h3>Air humidity</h3>
        <p className="value">{r.humidity_pct.toFixed(0)}<small> %</small></p>
        <Scale value={r.humidity_pct} lo={0} hi={100} ends={["0", "100"]} />
        <p>{r.humidity_pct < 40 ? "Dry air" : r.humidity_pct < 70 ? "Moderate" : "Humid"}</p>
      </div>
      <div className="readout">
        <h3>Rain</h3>
        <p className="value">{r.rain_flag ? "Raining" : "None"}</p>
        <p>{r.rain_flag ? "The pump is held while it rains." : "Weather is not holding the pump."}</p>
      </div>
    </div>
  );
}
