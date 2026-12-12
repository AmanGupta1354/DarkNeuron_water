import { useEffect, useState } from "react";
import { api } from "./api.js";
import { RateBars } from "./charts.jsx";

export default function Insights({ model, forecaster, database, settings, run }) {
  const [eda, setEda] = useState(null);
  const [error, setError] = useState("");
  const [draft, setDraft] = useState(settings);
  useEffect(() => { api("/eda").then(setEda).catch((e) => setError(e.message)); }, []);

  const save = (e) => {
    e.preventDefault();
    const body = Object.fromEntries(Object.entries(draft).map(([k, v]) => [k, Number(v)]));
    run(() => api("/settings", "PUT", body));
  };

  return (
    <div className="columns">
      <section className="block">
        <h2>Model</h2>
        <p className="status">Model status: {model.state.replaceAll("_", " ")}</p>
        {model.state === "not_trained" && <p>No pump model is installed.</p>}
        {model.metrics && (
          <dl>
            <dt>Algorithm</dt><dd>{model.algorithm}</dd>
            <dt>Rows used</dt><dd>{model.rows}</dd>
            <dt>Real-label check F1</dt><dd>{model.real_check?.f1}</dd>
            <dt>Test F1</dt><dd>{model.metrics.f1}</dd>
            <dt>Test recall (pump ON)</dt><dd>{model.metrics.recall}</dd>
            <dt>Test ROC AUC</dt><dd>{model.metrics.roc_auc}</dd>
            <dt>540 rule F1</dt><dd>{model.baselines?.threshold_rule.f1}</dd>
          </dl>
        )}
        {model.error && <p className="error">{model.error}</p>}
      </section>

      <section className="block">
        <h2>Thresholds</h2>
        <form onSubmit={save} className="form">
          {Object.keys(draft).map((k) => (
            <label key={k}>{k.replaceAll("_", " ")}
              <input type="number" value={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />
            </label>
          ))}
          <button className="button" type="submit">Save</button>
        </form>
      </section>

      <section className="wide">
        <h2>Soil forecast model</h2>
        {forecaster.state !== "active" ? <p className="muted">{forecaster.state.replaceAll("_", " ")}</p> : (
          <div className="scroll"><table>
            <thead><tr><th>Ahead</th><th>Model</th><th>Average error</th><th>R²</th><th>Error if "no change"</th></tr></thead>
            <tbody>
              {Object.entries(forecaster.horizons).map(([h, r]) => (
                <tr key={h}><td>{h} h</td><td>{r.algorithm.replaceAll("_", " ")}</td><td>{r.test.mae}</td><td>{r.test.r2}</td><td>{r.baseline_no_change.mae}</td></tr>
              ))}
            </tbody>
          </table></div>
        )}
        <p className="muted tip">Database: {database.enabled ? `SQLite, ${database.readings} readings stored` : "off"}</p>
      </section>

      {error && <p className="error wide">{error}</p>}
      {eda && (
        <>
          <section className="wide">
            <h2>About this data</h2>
            <p>
              All {eda.rows.toLocaleString()} rows are used. The pump values matched the sensors only in the first{" "}
              {eda.observed_rows} rows (ON above resistance {eda.threshold} unless it rains). That rule labels the other{" "}
              {eda.rule_rows.toLocaleString()} rows, so those labels are derived, not measured.
              {" "}{eda.timestamps_repaired.toLocaleString()} timestamps were repaired.
            </p>
          </section>
          <RateBars title="Original label: pump ON rate by soil resistance" data={eda.pump_rate_by_soil_original} />
          <RateBars title="Final label: pump ON rate by soil resistance" data={eda.pump_rate_by_soil} />
          <RateBars title="Final label: pump ON rate by hour of day" data={eda.pump_rate_by_hour} />
        </>
      )}
    </div>
  );
}
