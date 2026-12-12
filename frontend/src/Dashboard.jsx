import { useEffect, useState } from "react";
import Agent from "./Agent.jsx";
import { api } from "./api.js";
import { SoilChart } from "./charts.jsx";
import { clock, day, fault, outlook, pump, soil } from "./farm.js";
import Plant from "./Plant.jsx";
import Readouts, { Dryness } from "./Readouts.jsx";
import Timer from "./Timer.jsx";

const STATUS = { scheduled: "Planned", running: "Running", done: "Done", paused: "Stopped" };

export default function Dashboard({ state, run }) {
  const [playing, setPlaying] = useState(false);
  const { latest, history, cycles, settings, manual_pause: paused } = state;
  const now = pump(state);
  const r = latest?.reading;
  const ahead = latest?.forecast ?? [];
  const broken = fault(latest);
  const believed = history.filter((h) => h.sensor?.ok !== false);

  // One hour of history per tick; the next tick waits for the previous response.
  useEffect(() => {
    if (!playing) return;
    const id = setTimeout(async () => {
      if (!(await run(() => api("/replay/step?hours=1", "POST")))) setPlaying(false);
    }, 1600); // leaves time to read the agent's steps
    return () => clearTimeout(id);
  }, [playing, state, run]);

  return (
    <>
      <div className="controls">
        <button className="button solid" onClick={() => { setPlaying(false); run(() => api("/test", "POST")); }}>
          Load test field
        </button>
        <button className="button" onClick={() => run(() => api("/replay/step?hours=1", "POST"))}>Predict next hour</button>
        <button className="button" onClick={() => setPlaying(!playing)}>{playing ? "Pause" : "Play"}</button>
        <button className="link" onClick={() => run(() => api("/replay/step?hours=24", "POST"))}>Next day</button>
        <button className="link" onClick={() => { setPlaying(false); run(() => api("/reset", "POST")); }}>Start over</button>
        {state.source === "test" && (
          <button className="link" onClick={() => { setPlaying(false); run(() => api("/test/fault", "POST")); }}>
            Unplug the sensor
          </button>
        )}
        <span className="muted">{state.source === "test" ? "Showing test field readings" : "Showing field history"}</span>
      </div>

      <Agent state={state} />

      <section className="portrait">
        <Plant soil={broken ? undefined : r?.soil_resistance} rain={!!r?.rain_flag} watering={now.on} />
        <div className="verdict">
          <h1>{now.title}</h1>
          <p className="reason">{now.text}</p>
          <button className={`button pump ${paused ? "solid" : ""}`}
            onClick={() => run(() => api("/pause", "POST", { paused: !paused }))}>
            {paused ? "Allow watering" : "Stop the pump"}
          </button>
          {r && (
            <>
              <Readouts reading={r} settings={settings} broken={!!broken} />
              <p className="muted">Field checked {day(r.timestamp)}, {clock(r.timestamp)}</p>
            </>
          )}
        </div>
      </section>

      {ahead.length > 0 && (
        <section>
          <h2>The next few hours</h2>
          <p className="reason">{outlook(r.soil_resistance, ahead, settings)}</p>
          <ol className="hours">
            {[{ hours: 0, soil_resistance: r.soil_resistance }, ...ahead].map((f) => {
              const s = soil(f.soil_resistance, settings);
              return (
                <li key={f.hours} className={`readout ${s.tone}`}>
                  <h3>{f.hours === 0 ? "Now" : `In ${f.hours} ${f.hours === 1 ? "hour" : "hours"}`}</h3>
                  <p className="value">{s.word}</p>
                  <Dryness level={s.level} />
                </li>
              );
            })}
          </ol>
        </section>
      )}

      <Timer />

      <div className="columns">
        <section>
          <h2>Soil over the past days</h2>
          <SoilChart history={believed} settings={settings} />
          {believed.length < history.length && <p className="muted">Readings from a faulty sensor are left out.</p>}
        </section>
        <section>
          <h2>Watering diary</h2>
          {cycles.length === 0 ? <p className="muted">No watering yet.</p> : (
            <table>
              <thead><tr><th>When</th><th>How long</th><th>Pump</th></tr></thead>
              <tbody>
                {cycles.slice(-6).reverse().map((c) => (
                  <tr key={c.id} className={c.status}>
                    <td>{day(c.start)}, {clock(c.start)}</td><td>{c.minutes} min</td><td>{STATUS[c.status]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

    </>
  );
}
