import { useState } from "react";

const W = 720, H = 220, L = 44, R = 12, T = 12, B = 24;

export function SoilChart({ history, settings }) {
  const [hover, setHover] = useState(null);
  if (history.length < 2) return <p className="muted">Play the history to see the soil trend.</p>;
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
  return (
    <>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Soil resistance over time"
        onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
        {[["dry", settings.dry_above], ["wet", settings.wet_below]].map(([name, v]) => (
          <g key={name}>
            <line className="threshold" x1={L} x2={W - R} y1={y(v)} y2={y(v)} />
            <text x={4} y={y(v) + 4}>{name} {v}</text>
          </g>
        ))}
        <polyline className="series" points={values.map((v, i) => `${x(i)},${y(v)}`).join(" ")} />
        {h && (
          <>
            <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} />
            <circle className="dot" cx={x(hover)} cy={y(values[hover])} r="4" />
          </>
        )}
        <text x={L} y={H - 6}>{fmt(history[0].reading.timestamp)}</text>
        <text x={W - R} y={H - 6} textAnchor="end">{fmt(history.at(-1).reading.timestamp)}</text>
      </svg>
      <p className="muted tip">
        {h ? `${fmt(h.reading.timestamp)} · resistance ${h.reading.soil_resistance.toFixed(0)} · ${h.action}` : "Hover for values. Higher means drier."}
      </p>
    </>
  );
}

export function RateBars({ data, title }) {
  const [hover, setHover] = useState(null);
  const slot = (W - L - R) / data.length;
  const y = (v) => T + (1 - v) * (H - T - B);
  return (
    <section>
      <h2>{title}</h2>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={title}>
        {[0, 0.5, 1].map((v) => (
          <g key={v}>
            <line className="grid" x1={L} x2={W - R} y1={y(v)} y2={y(v)} />
            <text x={4} y={y(v) + 4}>{v * 100}%</text>
          </g>
        ))}
        {data.map((d, i) => (
          <g key={d.label} onMouseEnter={() => setHover(d)} onMouseLeave={() => setHover(null)}>
            <rect x={L + i * slot} y={T} width={slot} height={H - T - B} fill="transparent" />
            <rect className="bar" x={L + i * slot + 1} y={y(d.value)} width={slot - 2} height={y(0) - y(d.value)} rx="3" />
            {(data.length <= 10 || i % 3 === 0) && (
              <text x={L + i * slot + slot / 2} y={H - 6} textAnchor="middle">{d.label}</text>
            )}
          </g>
        ))}
      </svg>
      <p className="muted tip">{hover ? `${hover.label}: pump ON ${(hover.value * 100).toFixed(1)}%` : "Hover a bar for its value."}</p>
    </section>
  );
}

export const fmt = (iso) =>
  new Date(iso).toLocaleString(undefined, { day: "2-digit", month: "short", year: "2-digit", hour: "2-digit", minute: "2-digit" });
