// Why not a plain timer? What the soil was like, over a recorded month, each time one would fire.
import { useEffect, useState } from "react";
import { api } from "./api.js";
import { L } from "./lang.js";

const label = (h) => `${String(h).padStart(2, "0")}:00`;

export default function Timer() {
  const [data, setData] = useState(null);
  const [hour, setHour] = useState(18);
  useEffect(() => {
    api("/timer").then(setData).catch(() => setData(null));
  }, []);
  if (!data) return null;
  const at = data.hours[hour];
  const kinds = [
    ["wet", L("Wet or raining: water wasted", "गीली या बारिश: पानी बेकार")],
    ["moist", L("Moist: not needed yet", "नम: अभी ज़रूरत नहीं")],
    ["dry", L("Dry: water needed", "सूखी: पानी चाहिए")],
  ];

  return (
    <section className="timer">
      <h2>{L("Would a fixed timer do as well?", "क्या तय समय वाला टाइमर काफ़ी है?")}</h2>
      <p className="reason">
        {L(`A timer set for ${label(hour)} would have run ${data.days} times in a recorded month: ${at.wet} on wet soil or in rain, ${at.moist} on moist soil and ${at.dry} on dry soil.`,
          `${label(hour)} पर लगा टाइमर रिकॉर्ड किए गए महीने में ${data.days} बार चलता: ${at.wet} बार गीली मिट्टी या बारिश में, ${at.moist} बार नम मिट्टी पर और ${at.dry} बार सूखी मिट्टी पर।`)}
      </p>
      <div className="day" role="group" aria-label={L("Choose the time the timer runs", "टाइमर का समय चुनें")}>
        {data.hours.map((h) => (
          <button key={h.hour} aria-pressed={h.hour === hour} onClick={() => setHour(h.hour)}
            title={L(`${label(h.hour)}: wet ${h.wet}, moist ${h.moist}, dry ${h.dry} days`, `${label(h.hour)}: गीली ${h.wet}, नम ${h.moist}, सूखी ${h.dry} दिन`)}>
            <span className="stack">
              {kinds.map(([k]) => <i key={k} className={k} style={{ flexGrow: h[k] }} />)}
            </span>
            <span className="at">{h.hour % 6 === 0 ? label(h.hour) : ""}</span>
          </button>
        ))}
      </div>
      <p className="key">
        {kinds.map(([k, text]) => <span key={k}><i className={k} />{text}</span>)}
      </p>
      <p className="muted">
        {L(`Pick any time. The soil turned dry on ${data.dry_days} of the ${data.days} days, so no clock time suits every day. Furrow reads the soil each hour instead.`,
          `कोई भी समय चुनें। ${data.days} में से ${data.dry_days} दिन मिट्टी सूखी हुई, इसलिए कोई एक समय हर दिन ठीक नहीं बैठता। Furrow हर घंटे मिट्टी पढ़ता है।`)}
      </p>
    </section>
  );
}
