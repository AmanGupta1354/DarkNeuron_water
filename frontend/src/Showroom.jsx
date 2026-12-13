// Scroll to walk down a hall; each exhibit is one part of the system.
import { useMemo, useRef, useState } from "react";
import { Canvas, clamp, seeded } from "./points.jsx";

const WATER = "#7cc0cc", CHALK = "#eef0ea", SILT = "#c8a96a", MOSS = "#9dbb6a";
const SPACING = 7;

function exhibits() {
  const r = seeded(19);
  const probe = [], forecast = [], brain = [], water = [];
  for (let i = 0; i < 1100; i++) {
    const side = r() < 0.5 ? -0.22 : 0.22, y = r() * 1.3 - 0.2, a = r() * 6.283;
    probe.push([side + Math.cos(a) * 0.06, y, Math.sin(a) * 0.06, CHALK]);
  }
  for (let i = 0; i < 600; i++)
    probe.push([r() * 0.7 - 0.35, -0.55 + r() * 0.36, (r() < 0.5 ? -1 : 1) * 0.08, WATER]);
  for (let i = 0; i < 1600; i++) {
    const u = r(), x = u * 2.2 - 1.1, z = r() * 0.6 - 0.3;
    forecast.push([x, -Math.sin(u * 12.6) * 0.45 + z * 0.15, z, u > 0.75 ? SILT : WATER]);
  }
  for (let i = 0; i < 1500; i++) {
    // three rings: rules first, then the two models
    const ring = Math.floor(r() * 3), a = r() * 6.283, R = 0.85 - ring * 0.25;
    const x = Math.cos(a) * R + (r() - 0.5) * 0.04, y = Math.sin(a) * R + (r() - 0.5) * 0.04;
    brain.push([x, y, (ring - 1) * 0.3, [CHALK, WATER, MOSS][ring]]);
  }
  for (let i = 0; i < 500; i++) water.push([r() * 2 - 1, -0.6 + (r() - 0.5) * 0.07, (r() - 0.5) * 0.07, CHALK]);
  for (let i = 0; i < 700; i++) {
    const lane = Math.floor(r() * 5);
    water.push([lane * 0.42 - 0.84 + (r() - 0.5) * 0.04, -0.55 + r() * 1.5, (r() - 0.5) * 0.04, WATER, true]);
  }
  return [probe, forecast, brain, water];
}

function hall() {
  const r = seeded(23);
  const pts = [];
  for (let z = 2; z < 4 + SPACING * 4; z += 2.6)
    for (const x of [-4.2, 4.2])
      for (let i = 0; i < 150; i++) pts.push([x, -2.2 + r() * 3.7, z + r() * 0.1]);
  const end = SPACING * 4 + 4;
  for (let i = 0; i < 4200; i++) pts.push([r() * 8.4 - 4.2, 1.5, r() * end]);
  // floor and ceiling edges give the eye lines to walk along
  for (let z = 0; z < end; z += 0.09)
    for (const x of [-4.2, -2.1, 2.1, 4.2]) pts.push([x, 1.5, z]);
  for (let z = 0; z < end; z += 0.09)
    for (const x of [-4.2, 4.2]) pts.push([x, -2.2, z]);
  return pts;
}

export default function Showroom() {
  const section = useRef(null);
  const [at, setAt] = useState(0);
  const shapes = useMemo(exhibits, []);
  const walls = useMemo(hall, []);
  const captions = [
    ["The reading", "Every hour your field reports how dry the soil is, the temperature, the humidity and the rain."],
    ["The forecast", "The last day of readings shows how the soil is likely to be 1, 3 and 6 hours from now."],
    ["The decision", "Rain or wet soil always keeps the pump off. Only then does it decide whether to water."],
    ["The water", "Cycles run 10 to 45 minutes, in the cool hours unless the soil is very dry."],
  ];

  const draw = (ctx, w, h, t) => {
    const box = section.current.getBoundingClientRect();
    const p = clamp(-box.top / (box.height - window.innerHeight));
    const nearest = Math.round(p * (captions.length - 1));
    if (nearest !== at) setAt(nearest);
    const cam = p * SPACING * (captions.length - 1);
    const f = h * 0.9, narrow = w < 760;
    const offset = narrow ? 0 : Math.min(1.5, (w / h) * 0.9);
    ctx.clearRect(0, 0, w, h);

    const put = (x, y, z, color, size) => {
      const dz = z - cam;
      if (dz < 0.6 || dz > 17) return;
      ctx.globalAlpha = clamp(1.25 - dz / 13) * clamp(dz - 0.6);
      ctx.fillStyle = color;
      const s = Math.max(0.7, size / dz);
      ctx.fillRect(w / 2 + (x * f) / dz, h * (narrow ? 0.38 : 0.5) + (y * f) / dz, s, s);
    };
    // leaf green for the rows at the sides, warm soil underfoot
    for (const [x, y, z] of walls) put(x, y, z, y === 1.5 ? "#c09a64" : "#9cb46c", 11);
    shapes.forEach((shape, i) => {
      const cz = 4 + SPACING * i, cx = (i % 2 ? -1 : 1) * offset;
      const yaw = Math.sin(t * 0.5 + i) * 0.45;
      const c = Math.cos(yaw), s = Math.sin(yaw);
      for (const [x, y, z, color, falls] of shape) {
        const yy = falls ? ((y + 0.55 + t * 0.55) % 1.5) - 0.55 : y;
        put(cx + x * c - z * s, yy, cz + x * s + z * c, color, 11);
      }
      for (let k = 0; k < 160; k++) {
        const a = (k / 160) * 6.283;
        put(cx + Math.cos(a) * 1.05, 1.45, cz + Math.sin(a) * 0.6, SILT, 8);
      }
    });
    ctx.globalAlpha = 1;
  };

  return (
    <section ref={section} id="showroom" className="showroom">
      <div className="stage">
        <Canvas draw={draw} label="A hall with four exhibits: probe, forecast, decision and water" />
        {captions.map(([title, text], i) => (
          <div key={title} className={`caption ${i % 2 ? "right" : "left"} ${i === at ? "on" : ""}`}>
            <h2>{title}</h2>
            <p>{text}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
