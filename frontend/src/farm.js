// Turns sensor numbers and controller states into words a farmer or pump operator uses.
import { clamp } from "./points.jsx";

export function soil(value, s) {
  const level = clamp((value - (s.wet_below - 80)) / (s.critical_above + 40 - (s.wet_below - 80)));
  if (value <= s.wet_below) return { word: "Wet", level, tone: "wet" };
  if (value < s.dry_above) return { word: "Moist", level, tone: "moist" };
  if (value < s.critical_above) return { word: "Dry", level, tone: "dry" };
  return { word: "Very dry", level, tone: "dry" };
}

export const heat = (t) => (t < 18 ? "Cool" : t < 30 ? "Warm" : "Hot");
export const air = (h) => (h < 40 ? "Dry air" : h < 70 ? "Comfortable" : "Humid");

/** What is wrong with the sensor in the latest reading, or null. */
export const fault = (latest) => latest?.sensor?.problem ?? null;

export const clock = (d) => new Date(d).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
export const day = (d) => new Date(d).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });

/** "today at 5:00 PM", counted from the time of the latest field reading. */
export function when(start, now) {
  const days = Math.round((new Date(start).setHours(0, 0, 0, 0) - new Date(now).setHours(0, 0, 0, 0)) / 86400000);
  const name = days === 0 ? "today" : days === 1 ? "tomorrow" : `on ${day(start)}`;
  return `${name} at ${clock(start)}`;
}

export function pump({ latest, cycles, settings, manual_pause }) {
  if (manual_pause) return { title: "You stopped the pump", text: "It stays off until you allow watering again." };
  if (!latest) return { title: "Waiting for your field", text: "Load the test field, or press Play, to see readings." };
  if (fault(latest))
    return { title: "Check your soil sensor", text: `${fault(latest)} The pump stays off until readings look normal again.` };
  const running = cycles.find((c) => c.status === "running");
  if (running) {
    const end = new Date(new Date(running.start).getTime() + running.minutes * 60000);
    return { title: "Watering now", text: `The pump runs until ${clock(end)}.`, on: true };
  }
  const next = cycles.find((c) => c.status === "scheduled");
  if (next)
    return { title: "Watering is planned", text: `The pump starts ${when(next.start, latest.reading.timestamp)} and runs for ${next.minutes} minutes.` };
  if (latest.reading.rain_flag) return { title: "Pump off, it is raining", text: "No need to water while it rains." };
  if (soil(latest.reading.soil_resistance, settings).tone === "wet")
    return { title: "Pump off, soil is wet", text: "Your field does not need water now." };
  return { title: "Pump off", text: "The soil still holds enough water. We are keeping watch." };
}

export function outlook(now, forecast, s) {
  const dryIn = forecast.find((f) => f.soil_resistance >= s.dry_above);
  if (now < s.dry_above && dryIn) return `The soil is likely to turn dry in about ${dryIn.hours} ${dryIn.hours === 1 ? "hour" : "hours"}.`;
  const last = soil(forecast.at(-1).soil_resistance, s).word;
  const first = soil(now, s).word;
  return last === first ? `The soil should stay ${first.toLowerCase()} for the next few hours.`
    : `The soil is likely to be ${last.toLowerCase()} in a few hours.`;
}
