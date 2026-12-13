// Turns sensor numbers and controller states into words a farmer or pump operator uses.
import { hindi, L } from "./lang.js";
import { clamp } from "./points.jsx";

export function soil(value, s) {
  const level = clamp((value - (s.wet_below - 80)) / (s.critical_above + 40 - (s.wet_below - 80)));
  if (value <= s.wet_below) return { word: L("Wet", "गीली"), level, tone: "wet" };
  if (value < s.dry_above) return { word: L("Moist", "नम"), level, tone: "moist" };
  if (value < s.critical_above) return { word: L("Dry", "सूखी"), level, tone: "dry" };
  return { word: L("Very dry", "बहुत सूखी"), level, tone: "dry" };
}

export const heat = (t) => (t < 18 ? L("Cool", "ठंडा") : t < 30 ? L("Warm", "गुनगुना") : L("Hot", "गरम"));
export const air = (h) => (h < 40 ? L("Dry air", "सूखी हवा") : h < 70 ? L("Comfortable", "सामान्य") : L("Humid", "उमस"));

// The backend words its sensor problems in English.
const PROBLEMS = [
  ["unplugged", "मिट्टी का सेंसर निकला हुआ या खराब लगता है।"],
  ["stuck", "मिट्टी के सेंसर की रीडिंग घंटों से नहीं बदली। वह अटक गया होगा।"],
  ["soil reading jumped", "मिट्टी की रीडिंग अचानक बहुत बदल गई, यह सही नहीं हो सकती।"],
  ["temperature jumped", "तापमान अचानक बहुत बदल गया, यह सही नहीं हो सकता।"],
  ["humidity jumped", "हवा की नमी अचानक बहुत बदल गई, यह सही नहीं हो सकती।"],
  ["settle", "अचानक बदलाव के बाद सेंसर के स्थिर होने का इंतज़ार है।"],
];

/** What is wrong with the sensor in the latest reading, or null. */
export function fault(latest) {
  const problem = latest?.sensor?.problem;
  if (!problem) return null;
  return hindi() ? PROBLEMS.find(([key]) => problem.includes(key))?.[1] ?? problem : problem;
}

export const clock = (d) => new Date(d).toLocaleTimeString(L(undefined, "hi-IN"), { hour: "numeric", minute: "2-digit", ...(hindi() && { hourCycle: "h23" }) });
export const day = (d) => new Date(d).toLocaleDateString(L(undefined, "hi-IN"), { weekday: "short", day: "numeric", month: "short" });

/** "today at 5:00 PM", counted from the time of the latest field reading. */
export function when(start, now) {
  const days = Math.round((new Date(start).setHours(0, 0, 0, 0) - new Date(now).setHours(0, 0, 0, 0)) / 86400000);
  const name = days === 0 ? L("today", "आज") : days === 1 ? L("tomorrow", "कल") : L(`on ${day(start)}`, `${day(start)} को`);
  return L(`${name} at ${clock(start)}`, `${name} ${clock(start)} बजे`);
}

/** What the soil did after the last watering, in a sentence. Null when nothing has run. */
export function watering({ cycles, settings }) {
  const c = cycles.find((x) => (x.status === "running" || x.status === "done") && x.before !== undefined);
  if (!c) return null;
  const at = clock(c.start);
  if (!c.result)
    return { tone: "wait", text: L(`Watering from ${at}: waiting for it to soak in, then I will check.`, `${at} की सिंचाई: पानी के सोखने का इंतज़ार, फिर जाँच होगी।`) };
  if (c.result === "no_effect")
    return { tone: "bad", text: L(`I watered ${c.minutes} minutes at ${at}, but the soil did not get wetter. Check the pump and pipe.`, `${at} पर ${c.minutes} मिनट पानी दिया, पर मिट्टी गीली नहीं हुई। पंप और पाइप जाँचें।`) };
  if (c.result === "unclear")
    return { tone: "wait", text: L(`I cannot tell what the ${at} watering did: rain or missing readings got in the way.`, `${at} की सिंचाई का असर पता नहीं चला: बारिश या रीडिंग की कमी आड़े आई।`) };
  const before = soil(c.before, settings).word, after = soil(c.after, settings).word;
  const change = before === after ? L("the soil got wetter", "मिट्टी और गीली हुई")
    : L(`the soil went from ${before.toLowerCase()} to ${after.toLowerCase()}`, `मिट्टी ${before} से ${after} हो गई`);
  return { tone: "good", text: L(`It worked. After ${c.minutes} minutes of water at ${at}, ${change}.`, `असर हुआ। ${at} पर ${c.minutes} मिनट पानी के बाद ${change}।`) };
}

export function pump({ latest, cycles, settings, manual_pause, pump_alert }) {
  if (manual_pause) return { title: L("You stopped the pump", "आपने पंप रोक दिया है"), text: L("It stays off until you allow watering again.", "जब तक आप सिंचाई चालू नहीं करेंगे, पंप बंद रहेगा।") };
  if (!latest) return { title: L("Waiting for your field", "खेत की जानकारी का इंतज़ार"), text: L("Start the practice field to see how it works.", "यह कैसे काम करता है देखने के लिए अभ्यास खेत शुरू करें।") };
  if (fault(latest))
    return { title: L("Check your soil sensor", "मिट्टी का सेंसर जाँचें"), text: L(`${fault(latest)} The pump stays off until readings look normal again.`, `${fault(latest)} रीडिंग सामान्य होने तक पंप बंद रहेगा।`) };
  if (pump_alert)
    return { title: L("Check your pump", "पंप जाँचें"), text: L(`${pump_alert} I have stopped watering until you do.`, "पानी देने पर भी मिट्टी नहीं बदली। पंप और पाइप जाँचें। तब तक सिंचाई बंद है।") };
  const running = cycles.find((c) => c.status === "running");
  if (running) {
    const end = new Date(new Date(running.start).getTime() + running.minutes * 60000);
    return { title: L("Watering now", "सिंचाई चल रही है"), text: L(`The pump runs until ${clock(end)}.`, `पंप ${clock(end)} बजे तक चलेगा।`), on: true };
  }
  const next = cycles.find((c) => c.status === "scheduled");
  if (next)
    return {
      title: L("Watering is planned", "सिंचाई तय है"),
      text: L(`The pump starts ${when(next.start, latest.reading.timestamp)} and runs for ${next.minutes} minutes.`,
        `पंप ${when(next.start, latest.reading.timestamp)} शुरू होगा और ${next.minutes} मिनट चलेगा।`),
    };
  if (latest.reading.rain_flag) return { title: L("Pump off, it is raining", "बारिश हो रही है, पंप बंद है"), text: L("No need to water while it rains.", "बारिश में सिंचाई की ज़रूरत नहीं।") };
  if (latest.note === "soak")
    return { title: L("Letting the water soak in", "पानी सोखने दे रहे हैं"), text: L("I will read the soil again before giving more.", "और पानी देने से पहले मिट्टी फिर पढ़ूँगा।") };
  if (latest.note === "forecast")
    return { title: L("No water needed", "पानी की ज़रूरत नहीं"), text: L("The soil is getting wetter on its own, so I am saving the water.", "मिट्टी अपने आप गीली हो रही है, इसलिए पानी बचा रहे हैं।") };
  if (soil(latest.reading.soil_resistance, settings).tone === "wet")
    return { title: L("Pump off, soil is wet", "मिट्टी गीली है, पंप बंद है"), text: L("Your field does not need water now.", "आपके खेत को अभी पानी नहीं चाहिए।") };
  return { title: L("Pump off", "पंप बंद है"), text: L("The soil still holds enough water. We are keeping watch.", "मिट्टी में अभी काफ़ी पानी है। हम नज़र रखे हुए हैं।") };
}

export function outlook(now, forecast, s) {
  const dryIn = forecast.find((f) => f.soil_resistance >= s.dry_above);
  if (now < s.dry_above && dryIn) return L(`The soil is likely to turn dry in about ${dryIn.hours} ${dryIn.hours === 1 ? "hour" : "hours"}.`,
      `मिट्टी लगभग ${dryIn.hours} घंटे में सूखी हो सकती है।`);
  const last = soil(forecast.at(-1).soil_resistance, s).word;
  const first = soil(now, s).word;
  return last === first
    ? L(`The soil should stay ${first.toLowerCase()} for the next few hours.`, `अगले कुछ घंटे मिट्टी ${first} रहेगी।`)
    : L(`The soil is likely to be ${last.toLowerCase()} in a few hours.`, `कुछ घंटों में मिट्टी ${last} हो सकती है।`);
}
