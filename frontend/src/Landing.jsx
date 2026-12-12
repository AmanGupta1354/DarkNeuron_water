import Footer from "./Footer.jsx";
import Landscape from "./Landscape.jsx";
import { NAME } from "./Logo.jsx";
import RainWord from "./RainWord.jsx";
import Showroom from "./Showroom.jsx";

export default function Landing() {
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
      <Showroom />
      <section className="closing">
        <h2>See it decide, hour by hour</h2>
        <a className="button solid" href="#/dashboard">Open the dashboard</a>
      </section>
      <Footer />
    </div>
  );
}
