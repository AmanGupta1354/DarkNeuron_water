// The few moments worth telling an operator about, newest first.
import { fault, soil } from "./farm.js";
import { L } from "./lang.js";

export function events({ history, cycles, settings }) {
  const out = [];
  const add = (at, text, tone) => out.push({ at, text, tone });
  history.forEach((h, i) => {
    const r = h.reading, was = history[i - 1];
    if (!was) return;
    const ok = h.sensor?.ok !== false, wasOk = was.sensor?.ok !== false;
    if (!ok && wasOk) add(r.timestamp, L(`Sensor problem, pump kept off. ${fault(h)}`, `सेंसर में खराबी, पंप बंद रखा। ${fault(h)}`), "bad");
    if (ok && !wasOk) add(r.timestamp, L("The sensor is reading normally again.", "सेंसर फिर ठीक पढ़ रहा है।"), "good");
    if (r.rain_flag && !was.reading.rain_flag) add(r.timestamp, L("Rain started. No watering while it rains.", "बारिश शुरू हुई। बारिश में सिंचाई नहीं।"));
    if (!r.rain_flag && was.reading.rain_flag) add(r.timestamp, L("Rain stopped.", "बारिश रुक गई।"));
    if (ok && wasOk && soil(r.soil_resistance, settings).tone === "dry" && soil(was.reading.soil_resistance, settings).tone !== "dry")
      add(r.timestamp, L("The soil became dry.", "मिट्टी सूख गई।"));
  });
  const since = history[0]?.reading.timestamp;
  cycles.forEach((c) => {
    if (c.status !== "running" && c.status !== "done") return;
    if (since && new Date(c.start) < new Date(since)) return;
    const result = c.result === "worked" ? L(" The soil got wetter.", " मिट्टी गीली हुई।")
      : c.result === "no_effect" ? L(" The soil did not change: check the pump.", " मिट्टी नहीं बदली: पंप जाँचें।")
      : "";
    add(c.start, L(`Pump ran for ${c.minutes} minutes.`, `पंप ${c.minutes} मिनट चला।`) + result,
      c.result === "no_effect" ? "bad" : "water");
  });
  return out.sort((a, b) => new Date(b.at) - new Date(a.at));
}
