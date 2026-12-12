import { useState } from "react";
import { clock, day, soil } from "./farm.js";

const W = 720, H = 220, L = 46, R = 12, T = 12, B = 26;

/** Dryness of the soil over time. Higher on the chart means drier. */
export function SoilChart({ history, settings }) {
  const [hover, setHover] = useState(null);
  if (history.length < 2) return <p className="muted">The picture builds up as readings arrive.</p>;
  const values = history.map((h) => h.reading.soil_resistance);
  const lo = Math.min(...values, settings.wet_below) - 20;
  const hi = Math.max(...values, settings.dry_above) + 20;
  const x = (i) => L + (i / (history.length - 1)) * (W - L - R);
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const onMove = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    const i = Math.round(((px - L) / (W - L - R)) * (history.length - 1));
    setHover(Math.max(0, Math.min(history.length - 1, i)));
  };
  const h = hover !== null ? history[hover] : null;
  const stamp = (i) => history.at(i).reading.timestamp;
  return (
    <>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="How dry the soil has been"
        onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
        {[["Dry", settings.dry_above], ["Wet", settings.wet_below]].map(([name, v]) => (
          <g key={name}>
            <line className="threshold" x1={L} x2={W - R} y1={y(v)} y2={y(v)} />
            <text x={4} y={y(v) + (name === "Dry" ? -2 : 12)}>{name}</text>
          </g>
        ))}
        <polyline className="series" points={values.map((v, i) => `${x(i)},${y(v)}`).join(" ")} />
        {h && (
          <>
            <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} />
            <circle className="dot" cx={x(hover)} cy={y(values[hover])} r="4" />
          </>
        )}
        <text x={L} y={H - 6}>{day(stamp(0))}</text>
        <text x={W - R} y={H - 6} textAnchor="end">{day(stamp(-1))}</text>
      </svg>
      <p className="muted tip">
        {h ? `${day(h.reading.timestamp)}, ${clock(h.reading.timestamp)}: soil ${soil(h.reading.soil_resistance, settings).word.toLowerCase()}`
          : "Touch the line to see any moment. The higher it goes, the drier the soil."}
      </p>
    </>
  );
}
