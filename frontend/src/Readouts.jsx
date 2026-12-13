// What the field is like right now.
import { air, heat, soil } from "./farm.js";
import { L } from "./lang.js";

export function Dryness({ level }) {
  return (
    <div className="gauge" aria-hidden="true">
      <div className="track"><b className="needle" style={{ left: `${level * 100}%` }} /></div>
      <div className="ends"><span>{L("Wet", "गीली")}</span><span>{L("Dry", "सूखी")}</span></div>
    </div>
  );
}

export default function Readouts({ reading: r, settings, broken }) {
  const s = soil(r.soil_resistance, settings);
  return (
    <div className="readouts">
      <div className={`readout ${broken ? "dry" : s.tone}`}>
        <h3>{L("Soil", "मिट्टी")}</h3>
        <p className="value">{broken ? L("Unclear", "अस्पष्ट") : s.word}</p>
        {broken ? <p>{L("Sensor needs checking", "सेंसर जाँचें")}</p> : <Dryness level={s.level} />}
      </div>
      <div className="readout">
        <h3>{L("Weather", "मौसम")}</h3>
        <p className="value">{r.temperature_C.toFixed(0)}°</p>
        <p>{heat(r.temperature_C)}</p>
      </div>
      <div className="readout">
        <h3>{L("Air", "हवा")}</h3>
        <p className="value">{r.humidity_pct.toFixed(0)}%</p>
        <p>{air(r.humidity_pct)}</p>
      </div>
      <div className="readout">
        <h3>{L("Rain", "बारिश")}</h3>
        <p className="value">{r.rain_flag ? L("Yes", "हाँ") : L("No", "नहीं")}</p>
        <p>{r.rain_flag ? L("Raining now", "अभी बारिश") : L("Clear of rain", "आसमान साफ़")}</p>
      </div>
    </div>
  );
}
