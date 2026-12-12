// A plant grows from the soil while the fonts and the controller get ready.
import { useEffect, useState } from "react";
import { api } from "./api.js";
import { NAME } from "./Logo.jsx";
import Plant from "./Plant.jsx";
import { calm } from "./points.jsx";

const GROW = 2.4; // seconds

export default function Loader({ onDone }) {
  const [leaving, setLeaving] = useState(false);
  useEffect(() => {
    let live = true;
    const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
    const ready = Promise.allSettled([document.fonts.load("40px Marcellus"), api("/state")]);
    Promise.all([Promise.race([ready, wait(6000)]), wait(calm() ? 300 : GROW * 1000 + 300)])
      .then(() => live && setLeaving(true));
    return () => {
      live = false;
    };
  }, []);
  useEffect(() => {
    if (!leaving) return;
    const id = setTimeout(onDone, 600);
    return () => clearTimeout(id);
  }, [leaving, onDone]);

  return (
    <div className={`loader ${leaving ? "leaving" : ""}`} role="status">
      <Plant soil={480} grow={GROW} />
      <p className="brand">{NAME}</p>
      <p className="muted">Reading the field</p>
    </div>
  );
}
