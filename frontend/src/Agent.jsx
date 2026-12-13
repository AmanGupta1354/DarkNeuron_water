// Why the controller decided what it did this hour: each question it asked, and the answer.
import { air, fault, heat, outlook, soil, watering, when } from "./farm.js";
import { L } from "./lang.js";

function answers(state) {
  const { latest, settings, cycles, manual_pause, pump_alert } = state;
  const r = latest.reading;
  const broken = fault(latest);
  const held = manual_pause ? L("You stopped it.", "आपने रोका है।")
    : broken ? L("The sensor cannot be trusted.", "सेंसर पर भरोसा नहीं।")
    : pump_alert ? L("The last watering did nothing.", "पिछली सिंचाई का असर नहीं हुआ।")
    : r.rain_flag ? L("It is raining.", "बारिश हो रही है।")
    : latest.action === "PAUSE" ? L("The soil is wet enough.", "मिट्टी काफ़ी गीली है।")
    : null;
  const next = cycles.find((c) => c.status === "running") ?? cycles.find((c) => c.status === "scheduled");
  const plan = !next ? ""
    : next.status === "running" ? L(`Water now for ${next.minutes} minutes.`, `अभी ${next.minutes} मिनट पानी दें।`)
    : L(`Water ${when(next.start, r.timestamp)} for ${next.minutes} minutes.`, `${when(next.start, r.timestamp)} ${next.minutes} मिनट पानी दें।`);
  const word = soil(r.soil_resistance, settings).word;

  const rows = [
    [L("What is the field like?", "खेत कैसा है?"), L(
      `Soil ${broken ? "unclear" : word.toLowerCase()}, ${heat(r.temperature_C).toLowerCase()} at ${r.temperature_C.toFixed(0)}°, ${air(r.humidity_pct).toLowerCase()} air, ${r.rain_flag ? "raining" : "no rain"}.`,
      `मिट्टी ${broken ? "अस्पष्ट" : word}, तापमान ${r.temperature_C.toFixed(0)}°, हवा की नमी ${r.humidity_pct.toFixed(0)}%, ${r.rain_flag ? "बारिश हो रही है" : "बारिश नहीं"}।`)],
    [L("Is the sensor working?", "क्या सेंसर ठीक है?"), broken ?? L("Yes.", "हाँ।")],
    [L("Did the last watering work?", "क्या पिछली सिंचाई का असर हुआ?"), watering(state)?.text ?? L("No watering to check yet.", "अभी जाँचने को कोई सिंचाई नहीं।")],
    [L("Is anything stopping the pump?", "क्या कोई चीज़ पंप रोक रही है?"), held ?? L("No.", "नहीं।")],
  ];
  // the predictions are only asked when nothing is holding the pump
  if (!held) {
    rows.push([L("Will the field need water?", "क्या खेत को पानी चाहिए?"),
      r.soil_resistance >= settings.dry_above ? L("Yes, it is already dry.", "हाँ, पहले से सूखा है।")
        : latest.probability >= 0.5 ? L("Yes, soon.", "हाँ, जल्द।") : L("Not yet.", "अभी नहीं।")]);
    rows.push([L("What happens next?", "आगे क्या होगा?"), latest.forecast.length
      ? outlook(r.soil_resistance, latest.forecast, settings)
      : L("A full day of readings is needed first.", "पहले पूरे दिन की रीडिंग चाहिए।")]);
  }
  const decision = broken ? L("Keep the pump off and check the sensor.", "पंप बंद रखें और सेंसर जाँचें।")
    : pump_alert ? L("Keep the pump off and get it repaired.", "पंप बंद रखें और मरम्मत कराएँ।")
    : held ? L("Keep the pump off.", "पंप बंद रखें।")
    : latest.note === "soak" ? L("Wait for the water to soak in.", "पानी सोखने का इंतज़ार करें।")
    : latest.note === "forecast" ? L("Skip watering and save the water.", "पानी न दें, पानी बचाएँ।")
    : latest.action === "MONITOR" ? L("No watering needed yet.", "अभी पानी की ज़रूरत नहीं।")
    : plan || L("Keep watching.", "नज़र रखें।");
  rows.push([L("So the controller will", "इसलिए कंट्रोलर"), decision]);
  return rows;
}

export default function Agent({ state }) {
  if (!state.latest) return null;
  return (
    <section className="why">
      <h2>{L("Why it decided this", "यह फ़ैसला क्यों")}</h2>
      <dl>
        {answers(state).map(([question, answer]) => (
          <div key={question}>
            <dt>{question}</dt>
            <dd>{answer}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
