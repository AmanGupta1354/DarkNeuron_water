import { useEffect, useState } from "react";
import Agent from "./Agent.jsx";
import { api } from "./api.js";
import { events } from "./events.js";
import { SoilChart } from "./charts.jsx";
import { clock, day, fault, outlook, pump, soil, watering } from "./farm.js";
import { canSpeak, hindi, L, speak } from "./lang.js";
import Plant from "./Plant.jsx";
import Readouts, { Dryness } from "./Readouts.jsx";
import Timer from "./Timer.jsx";

export default function Dashboard({ state, run, onLanguage }) {
  const [playing, setPlaying] = useState(false);
  const { latest, history, cycles, settings, manual_pause: paused } = state;
  const now = pump(state);
  const result = watering(state);
  const stopped = paused || !!state.pump_alert;
  const crops = { rice: L("Rice", "धान"), vegetables: L("Vegetables", "सब्ज़ी"), wheat: L("Wheat", "गेहूँ"), millet: L("Millet", "बाजरा") };
  const r = latest?.reading;
  const ahead = latest?.forecast ?? [];
  const broken = fault(latest);
  const believed = history.filter((h) => h.sensor?.ok !== false);
  const [noVoice, setNoVoice] = useState(false);
  useEffect(() => {
    if (!canSpeak()) return;
    window.speechSynthesis.getVoices(); // some browsers load the list only after the first ask
    return () => window.speechSynthesis.cancel();
  }, []);

  const [eventful, setEventful] = useState(false);
  const log = events(state);
  const moment = `${state.pump_alert}|${broken}|${!!now.on}|${result?.tone}`;
  // Playing moves one hour every six seconds and stops by itself when something changes.
  useEffect(() => {
    if (!playing) return;
    const id = setTimeout(async () => {
      if (!(await run(() => api("/replay/step?hours=1", "POST")))) setPlaying(false);
    }, 6000);
    return () => clearTimeout(id);
  }, [playing, state, run]);
  const [seen, setSeen] = useState(moment);
  if (moment !== seen) {
    setSeen(moment);
    if (playing && (now.on || state.pump_alert || broken)) {
      setPlaying(false);
      setEventful(true);
    }
  }
  const step = (hours) => { setEventful(false); run(() => api(`/replay/step?hours=${hours}`, "POST")); };
  const practice = state.source === "test";

  return (
    <>
      <div className="settings">
        <p>{L("Furrow reads your field every hour and runs the pump only when the soil needs it.", "Furrow हर घंटे खेत पढ़ता है और पंप तभी चलाता है जब मिट्टी को पानी चाहिए।")}</p>
        <label className="crop">
          {L("Crop", "फ़सल")}
          <select value={state.crop} onChange={(e) => run(() => api("/crop", "POST", { crop: e.target.value }))}>
            {Object.entries(crops).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </select>
        </label>
        <button className="link" lang={hindi() ? "en" : "hi"} onClick={() => { window.speechSynthesis?.cancel(); setNoVoice(false); onLanguage(hindi() ? "en" : "hi"); }}>
          {hindi() ? "English" : "हिन्दी"}
        </button>
      </div>

      <div className="controls">
        {!practice ? (
          <>
            <button className="button solid" onClick={() => { setPlaying(false); run(() => api("/test", "POST")); }}>
              {L("Start practice field", "अभ्यास खेत शुरू करें")}
            </button>
            <span className="muted">{L("Try the controller on a simulated field.", "कंट्रोलर को एक नकली खेत पर आज़माएँ।")}</span>
          </>
        ) : (
          <>
            <button className="button solid" onClick={() => { setPlaying(false); step(1); }}>{L("Next hour", "अगला घंटा")}</button>
            <button className="button" onClick={() => { setEventful(false); setPlaying(!playing); }}>
              {playing ? L("Pause", "रोकें") : L("Play slowly", "धीरे चलाएँ")}
            </button>
            <button className="link" onClick={() => { setPlaying(false); step(24); }}>{L("Skip a day", "एक दिन आगे")}</button>
            <button className="link" onClick={() => { setPlaying(false); setEventful(false); run(() => api("/test", "POST")); }}>{L("Start again", "फिर से शुरू")}</button>
            <span className="muted" role="status">
              {eventful ? L("Paused: something changed. Read below.", "रुका: कुछ बदला है। नीचे पढ़ें।")
                : playing ? L("One hour every 6 seconds.", "हर 6 सेकंड में एक घंटा।")
                : L("Practice field: simulated.", "अभ्यास खेत: नकली।")}
            </span>
          </>
        )}
      </div>

      <section className="portrait">
        <Plant soil={broken ? undefined : r?.soil_resistance} rain={!!r?.rain_flag} watering={now.on} />
        <div className="verdict">
          {r && <p className="stamp">{day(r.timestamp)}, {clock(r.timestamp)}</p>}
          <p className={`motor ${now.on ? "on" : ""}`}>{now.on ? L("Pump ON", "पंप चालू") : L("Pump OFF", "पंप बंद")}</p>
          <h1>{now.title}</h1>
          <p className="reason">{now.text}</p>
          <p className="todo">{L("What you should do: ", "आपको क्या करना है: ")}{
            paused ? L("press Allow watering when you are ready.", "तैयार होने पर सिंचाई चालू करें दबाएँ।")
            : broken ? L("check the sensor wire and that the probe is in the soil.", "सेंसर का तार देखें और जाँचें कि वह मिट्टी में लगा है।")
            : state.pump_alert ? L("look at the pump and pipe, then press I fixed the pump.", "पंप और पाइप देखें, फिर पंप ठीक कर दिया दबाएँ।")
            : now.on ? L("nothing. Let it water.", "कुछ नहीं। पानी चलने दें।")
            : L("nothing. Furrow is watching the field.", "कुछ नहीं। Furrow खेत पर नज़र रख रहा है।")}
          </p>
          <button className={`button pump ${stopped ? "solid" : ""}`}
            onClick={() => run(() => api("/pause", "POST", { paused: !stopped }))}>
            {paused ? L("Allow watering", "सिंचाई चालू करें") : state.pump_alert ? L("I fixed the pump", "पंप ठीक कर दिया") : L("Stop the pump", "पंप रोकें")}
          </button>
          {canSpeak() && (
            <button className="link listen" onClick={() => setNoVoice(!speak(`${now.title}. ${now.text} ${result?.text ?? ""}`))}>
              {L("Read it aloud", "बोलकर सुनाएँ")}
            </button>
          )}
          {noVoice && <p className="muted" role="status">इस डिवाइस पर हिन्दी आवाज़ नहीं है।</p>}
          {result && <p className={`result ${result.tone}`}>{result.text}</p>}
          {practice && (
            <p className="problems">
              <span className="muted">{L("Try a problem:", "कोई खराबी आज़माएँ:")}</span>
              <button className="link" onClick={() => run(() => api("/test/pump", "POST", { broken: !state.pump_broken }))}>
                {state.pump_broken ? L("Repair the pump", "पंप ठीक करें") : L("Break the pump", "पंप खराब करें")}
              </button>
              <button className="link" onClick={() => { setPlaying(false); run(() => api("/test/fault", "POST")); }}>
                {L("Unplug the sensor", "सेंसर निकालें")}
              </button>
            </p>
          )}
          {r && (
            <>
              <Readouts reading={r} settings={settings} broken={!!broken} />
            </>
          )}
        </div>
      </section>

      <div className="columns">
        <Agent state={state} />
        <section>
          <h2>{L("What happened", "क्या-क्या हुआ")}</h2>
          {log.length === 0 ? <p className="muted">{L("Nothing yet.", "अभी कुछ नहीं।")}</p> : (
            <ol className="log">
              {log.slice(0, 7).map((e) => (
                <li key={e.at + e.text} className={e.tone}>
                  <span className="muted">{day(e.at)}, {clock(e.at)}</span>
                  {e.text}
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>

      {ahead.length > 0 && (
        <section>
          <h2>{L("The next few hours", "अगले कुछ घंटे")}</h2>
          <p className="reason">{outlook(r.soil_resistance, ahead, settings)}</p>
          <ol className="hours">
            {[{ hours: 0, soil_resistance: r.soil_resistance }, ...ahead].map((f) => {
              const s = soil(f.soil_resistance, settings);
              return (
                <li key={f.hours} className={`readout ${s.tone}`}>
                  <h3>{f.hours === 0 ? L("Now", "अभी") : L(`In ${f.hours} ${f.hours === 1 ? "hour" : "hours"}`, `${f.hours} घंटे बाद`)}</h3>
                  <p className="value">{s.word}</p>
                  <Dryness level={s.level} />
                </li>
              );
            })}
          </ol>
        </section>
      )}

      <Timer />

      <section>
        <h2>{L("Soil over the past days", "पिछले दिनों की मिट्टी")}</h2>
        <SoilChart history={believed} settings={settings} />
        {believed.length < history.length && <p className="muted">{L("Readings from a faulty sensor are left out.", "खराब सेंसर की रीडिंग शामिल नहीं हैं।")}</p>}
      </section>
    </>
  );
}
