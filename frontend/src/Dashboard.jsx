import { useEffect, useState } from "react";
import { api } from "./api.js";
import { SoilChart, fmt } from "./charts.jsx";
import Plant from "./Plant.jsx";
import Readouts from "./Readouts.jsx";

const HEADLINE = {
  PAUSE: "The pump is held",
  SCHEDULE: "Watering is planned",
  KEEP: "A cycle is already set",
  MONITOR: "Watching the soil",
};

export default function Dashboard({ state, run }) {
  const [playing, setPlaying] = useState(false);
  const [form, setForm] = useState({ soil_resistance: 700, temperature_C: 28, humidity_pct: 55, rain_flag: 0 });
  const { latest, history, cycles, settings, manual_pause: paused } = state;
  const watering = cycles.some((c) => c.status === "running");

  // One hour of history per tick; the next tick waits for the previous response.
  useEffect(() => {
    if (!playing) return;
    const id = setTimeout(async () => {
      if (!(await run(() => api("/replay/step?hours=1", "POST")))) setPlaying(false);
    }, 900);
    return () => clearTimeout(id);
  }, [playing, state, run]);

  const submit = (e) => {
    e.preventDefault();
    const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, Number(v)]));
    run(() => api("/readings", "POST", body));
  };
  const field = (key, label, min, max) => (
    <label>
      {label}
      <input type="number" step="any" min={min} max={max} required value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
    </label>
  );
  const r = latest?.reading;

  return (
    <>
      <section className="portrait">
        <Plant soil={r?.soil_resistance} rain={!!r?.rain_flag} watering={watering} />
        <div className="verdict">
          <h1>{latest ? (watering ? "Watering now" : HEADLINE[latest.action]) : "Waiting for a reading"}</h1>
          <p className="reason">{latest ? latest.reason : "Play the field history, or send a reading below."}</p>
          {r && <Readouts reading={r} previous={history.at(-2)?.reading} settings={settings} />}
          {latest?.forecast?.length > 0 && (
            <p className="ahead">
              Soil ahead: {latest.forecast.map((f) => `${f.soil_resistance.toFixed(0)} in ${f.hours} h`).join(", ")}.
            </p>
          )}
          {r && <p className="muted">Reading taken {fmt(r.timestamp)}</p>}
          <div className="actions">
            <button className="button solid" onClick={() => setPlaying(!playing)}>{playing ? "Stop" : "Play history"}</button>
            <button className="button" onClick={() => run(() => api("/replay/step?hours=24", "POST"))}>Advance 24 hours</button>
            <button className="button" onClick={() => run(() => api("/pause", "POST", { paused: !paused }))}>
              {paused ? "Release the pump" : "Hold the pump"}
            </button>
            <button className="link" onClick={() => { setPlaying(false); run(() => api("/reset", "POST")); }}>Start over</button>
          </div>
        </div>
      </section>

      <section>
        <h2>Soil over the last {history.length} readings</h2>
        <SoilChart history={history} settings={settings} />
      </section>

      <div className="columns">
        <section>
          <h2>Send a reading</h2>
          <form onSubmit={submit} className="form">
            {field("soil_resistance", "Soil resistance", 0, 1023)}
            {field("temperature_C", "Temperature, °C", -20, 60)}
            {field("humidity_pct", "Humidity, %", 0, 100)}
            <label>Rain
              <select value={form.rain_flag} onChange={(e) => setForm({ ...form, rain_flag: e.target.value })}>
                <option value={0}>No</option><option value={1}>Yes</option>
              </select>
            </label>
            <button className="button" type="submit">Send</button>
          </form>
        </section>
        <section>
          <h2>How it decided</h2>
          {latest ? <ol className="trace">{latest.trace.map((t, i) => <li key={i}>{t}</li>)}</ol>
            : <p className="muted">The steps appear here after the first reading.</p>}
        </section>
      </div>

      <section>
        <h2>Watering cycles</h2>
        {cycles.length === 0 ? <p className="muted">None yet.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Start</th><th>Minutes</th><th>Status</th><th>Why</th></tr></thead>
              <tbody>
                {cycles.map((c) => (
                  <tr key={c.id}><td>{fmt(c.start)}</td><td>{c.minutes}</td><td>{c.status}</td><td>{c.reason}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
