// A frosted-glass panel with the farm video showing through it.
import DropMark from "./DropMark.jsx";
import Landscape from "./Landscape.jsx";
import { L } from "./lang.js";
import { NAME } from "./Logo.jsx";

// On the landing page the fixed farm video already runs behind; elsewhere the footer brings its own.
export default function Footer({ video }) {
  return (
    <footer className={video ? "own-video" : undefined}>
      {video && <Landscape />}
      <div className="glass">
        <div>
          <p className="brand"><DropMark />{NAME}</p>
          <p>{L("Water only when the soil is dry.", "पानी तभी, जब मिट्टी सूखी हो।")}</p>
        </div>
        <ul>
          <li>{L("Waits while it rains", "बारिश में रुकता है")}</li>
          <li>{L("Waters in the cool hours", "ठंडे समय में पानी देता है")}</li>
          <li>{L("Stops the moment you say", "आपके कहते ही रुक जाता है")}</li>
        </ul>
        <nav>
          <a href="#/dashboard">{L("Dashboard", "डैशबोर्ड")}</a>
          <a href="#/chat">{L("Ask", "पूछें")}</a>
          <button className="link" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}>{L("Back to top", "ऊपर जाएँ")}</button>
        </nav>
      </div>
    </footer>
  );
}
