import { useState } from "react";
import { clock, day, soil } from "./farm.js";
import { L } from "./lang.js";

const W = 720, H = 220, LEFT = 46, R = 12, T = 12, B = 26;

/** Dryness of the soil over time. Higher on the chart means drier. */
export function SoilChart({ history, settings }) {
  const [hover, setHover] = useState(null);
  if (history.length < 2) return <p className="muted">{L("The picture builds up as readings arrive.", "रीडिंग आने पर यह चित्र बनता है।")}</p>;
  const values = history.map((h) => h.reading.soil_resistance);
  const lo = Math.min(...values, settings.wet_below) - 20;
  const hi = Math.max(...values, settings.dry_above) + 20;
  const x = (i) => LEFT + (i / (history.length - 1)) * (W - LEFT - R);
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const onMove = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    const i = Math.round(((px - LEFT) / (W - LEFT - R)) * (history.length - 1));
    setHover(Math.max(0, Math.min(history.length - 1, i)));
  };
  const h = hover !== null ? history[hover] : null;
  const stamp = (i) => history.at(i).reading.timestamp;
  return (
    <>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={L("How dry the soil has been", "मिट्टी कितनी सूखी रही")}
        onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
        {[[L("Dry", "सूखी"), settings.dry_above, -2], [L("Wet", "गीली"), settings.wet_below, 12]].map(([name, v, dy]) => (
          <g key={name}>
            <line className="threshold" x1={LEFT} x2={W - R} y1={y(v)} y2={y(v)} />
            <text x={4} y={y(v) + dy}>{name}</text>
          </g>
        ))}
        <polyline className="series" points={values.map((v, i) => `${x(i)},${y(v)}`).join(" ")} />
        {h && (
          <>
            <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} />
            <circle className="dot" cx={x(hover)} cy={y(values[hover])} r="4" />
          </>
        )}
        <text x={LEFT} y={H - 6}>{day(stamp(0))}</text>
        <text x={W - R} y={H - 6} textAnchor="end">{day(stamp(-1))}</text>
      </svg>
      <p className="muted tip">
        {h ? `${day(h.reading.timestamp)}, ${clock(h.reading.timestamp)}: ${L("soil", "मिट्टी")} ${soil(h.reading.soil_resistance, settings).word.toLowerCase()}`
          : L("Touch the line to see any moment. The higher it goes, the drier the soil.", "किसी भी समय को देखने के लिए रेखा को छुएँ। रेखा जितनी ऊपर, मिट्टी उतनी सूखी।")}
      </p>
    </>
  );
}
