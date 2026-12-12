// What the field is like right now.
import { air, heat, soil } from "./farm.js";

export function Dryness({ level }) {
  return (
    <div className="gauge" aria-hidden="true">
      <div className="track"><b className="needle" style={{ left: `${level * 100}%` }} /></div>
      <div className="ends"><span>Wet</span><span>Dry</span></div>
    </div>
  );
}

export default function Readouts({ reading: r, settings, broken }) {
  const s = soil(r.soil_resistance, settings);
  return (
    <div className="readouts">
      <div className={`readout ${broken ? "dry" : s.tone}`}>
        <h3>Soil</h3>
        <p className="value">{broken ? "Unclear" : s.word}</p>
        {broken ? <p>Sensor needs checking</p> : <Dryness level={s.level} />}
      </div>
      <div className="readout">
        <h3>Weather</h3>
        <p className="value">{r.temperature_C.toFixed(0)}°</p>
        <p>{heat(r.temperature_C)}</p>
      </div>
      <div className="readout">
        <h3>Air</h3>
        <p className="value">{r.humidity_pct.toFixed(0)}%</p>
        <p>{air(r.humidity_pct)}</p>
      </div>
      <div className="readout">
        <h3>Rain</h3>
        <p className="value">{r.rain_flag ? "Yes" : "No"}</p>
        <p>{r.rain_flag ? "Raining now" : "Clear of rain"}</p>
      </div>
    </div>
  );
}
