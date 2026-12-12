import { useEffect, useState } from "react";
import { api } from "./api.js";
import Landscape from "./Landscape.jsx";
import { NAME } from "./Logo.jsx";
import RainWord from "./RainWord.jsx";
import Showroom from "./Showroom.jsx";

export default function Landing() {
  const [error6h, setError6h] = useState(null);
  useEffect(() => {
    api("/state").then((s) => setError6h(s.forecaster.horizons?.["6"]?.test.mae)).catch(() => {});
  }, []);
  const walk = () => document.getElementById("showroom").scrollIntoView({ behavior: "smooth" });

  return (
    <div className="landing">
      <Landscape />
      <section className="hero">
        <RainWord />
        <h1>Water only when the soil is dry</h1>
        <p>{NAME} reads soil, air and rain each hour, looks six hours ahead, and decides whether to run the pump.</p>
        <div className="actions">
          <a className="button solid" href="#/dashboard">Open the dashboard</a>
          <button className="button" onClick={walk}>Walk through it</button>
        </div>
      </section>
      <Showroom error6h={error6h} />
      <section className="closing">
        <h2>See it decide, hour by hour</h2>
        <a className="button solid" href="#/dashboard">Open the dashboard</a>
      </section>
      <footer className="glass">
        <p className="brand">{NAME}</p>
        <p>Soil, air and rain, read every hour. Water only when it is needed.</p>
        <nav>
          <a href="#/dashboard">Dashboard</a>
          <a href="#/chat">Ask</a>
          <a href="#/data">Data and model</a>
        </nav>
      </footer>
    </div>
  );
}
