// Field rows running to the horizon, with a frosted-glass panel over them.
import DropMark from "./DropMark.jsx";
import { NAME } from "./Logo.jsx";

const ROWS = Array.from({ length: 17 }, (_, i) => -640 + i * 160);

export default function Footer() {
  return (
    <footer>
      <svg className="field" viewBox="0 0 1200 260" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
        <path className="hill" d="M0 90Q200 30 420 74T820 62T1200 80V260H0Z" />
        {ROWS.map((x, i) => (
          <path key={x} className={i % 2 ? "row light" : "row"} d={`M600 76L${x} 260L${x + 160} 260Z`} />
        ))}
        <path className="channel" d="M600 76L322 260L392 260Z" />
      </svg>
      <div className="glass">
        <div>
          <p className="brand"><DropMark />{NAME}</p>
          <p>Water only when the soil is dry.</p>
        </div>
        <ul>
          <li>Waits while it rains</li>
          <li>Waters in the cool hours</li>
          <li>Stops the moment you say</li>
        </ul>
        <nav>
          <a href="#/dashboard">Dashboard</a>
          <a href="#/chat">Ask</a>
          <button className="link" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}>Back to top</button>
        </nav>
      </div>
    </footer>
  );
}
