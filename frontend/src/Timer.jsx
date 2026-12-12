// Why not a plain timer? What the soil was like, over a recorded month, each time one would fire.
import { useEffect, useState } from "react";
import { api } from "./api.js";

const KINDS = [["wet", "Wet or raining: water wasted"], ["moist", "Moist: not needed yet"], ["dry", "Dry: water needed"]];
const label = (h) => `${String(h).padStart(2, "0")}:00`;

export default function Timer() {
  const [data, setData] = useState(null);
  const [hour, setHour] = useState(18);
  useEffect(() => {
    api("/timer").then(setData).catch(() => setData(null));
  }, []);
  if (!data) return null;
  const at = data.hours[hour];

  return (
    <section className="timer">
      <h2>Would a fixed timer do as well?</h2>
      <p className="reason">
        A timer set for {label(hour)} would have run {data.days} times in a recorded month: {at.wet} on wet
        soil or in rain, {at.moist} on moist soil and {at.dry} on dry soil.
      </p>
      <div className="day" role="group" aria-label="Choose the time the timer runs">
        {data.hours.map((h) => (
          <button key={h.hour} aria-pressed={h.hour === hour} onClick={() => setHour(h.hour)}
            title={`${label(h.hour)}: wet ${h.wet}, moist ${h.moist}, dry ${h.dry} days`}>
            <span className="stack">
              {KINDS.map(([k]) => <i key={k} className={k} style={{ flexGrow: h[k] }} />)}
            </span>
            <span className="at">{h.hour % 6 === 0 ? label(h.hour) : ""}</span>
          </button>
        ))}
      </div>
      <p className="key">
        {KINDS.map(([k, text]) => <span key={k}><i className={k} />{text}</span>)}
      </p>
      <p className="muted">
        Pick any time. The soil turned dry on {data.dry_days} of the {data.days} days, so no clock time suits
        every day. Furrow reads the soil each hour instead.
      </p>
    </section>
  );
}
