// Point-cloud portrait of the crop. Dry soil droops and yellows it; rain and watering show as drops.
import { useMemo, useRef } from "react";
import { Canvas, clamp, seeded } from "./points.jsx";

function seedPlant() {
  const r = seeded(31);
  const stem = Array.from({ length: 500 }, () => [r(), r() * 6.283]);
  const leaves = [];
  for (let k = 0; k < 9; k++) {
    const base = 0.25 + (k / 9) * 0.95, az = k * 2.4, len = 0.95 - (k / 9) * 0.3;
    for (let i = 0; i < 620; i++) leaves.push([base, az, len, r(), i < 90 ? (i % 3) - 1 : r() * 2 - 1, i < 90 && i % 3 === 1]);
  }
  const soil = Array.from({ length: 1600 }, () => [Math.sqrt(r()), r() * 6.283, r()]);
  const drops = Array.from({ length: 160 }, () => [r() * 2.4 - 1.2, r(), r() * 2.4 - 1.2]);
  return { stem, leaves, soil, drops };
}

const mix = (a, b, k) => `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * k)).join(",")})`;

export default function Plant({ soil, rain, watering, grow }) {
  const plant = useMemo(seedPlant, []);
  const shown = useRef(0.4);
  const born = useRef(null);
  const dryness = soil == null ? 0.25 : clamp((soil - 470) / 150);

  const draw = (ctx, w, h, t) => {
    shown.current += (dryness - shown.current) * (t ? 0.04 : 1);
    const d = shown.current;
    // growth: stem first, then each leaf unfurls from the bottom up
    born.current ??= t;
    const g = grow && t ? clamp((t - born.current) / grow) : 1;
    const stemTop = clamp(g / 0.6);
    const scale = Math.min(w / 2.1, h / 1.95);
    const yaw = t * 0.18, c = Math.cos(yaw), s = Math.sin(yaw);
    ctx.clearRect(0, 0, w, h);
    const put = (x, y, z, color, alpha, size = 2.1) => {
      const xr = x * c - z * s, zr = x * s + z * c;
      const persp = 3.2 / (3.2 + zr);
      ctx.globalAlpha = alpha * clamp(0.75 - zr * 0.35, 0.15, 1);
      ctx.fillStyle = color;
      ctx.fillRect(w / 2 + xr * scale * persp, h * 0.84 - (y - zr * 0.14) * scale * persp, size * persp, size * persp);
    };
    const leafColor = mix([157, 187, 106], [200, 169, 106], d);
    for (const [u, a] of plant.stem) if (u <= stemTop) put(Math.cos(a) * 0.03, u * 1.35, Math.sin(a) * 0.03, leafColor, 0.9);
    for (const [base, az, len, u, v, vein] of plant.leaves) {
      const open = clamp((g - 0.2 - (0.45 * (base - 0.25)) / 0.95) / 0.35);
      if (!open) continue;
      const reach = u * len * open;
      const lift = 0.85 - d * 0.9, bend = (0.55 + d * 1.5) * u;
      const e = lift - bend * 0.8;
      const half = Math.sin(Math.PI * u) * 0.17 * (1 - d * 0.4) * v * open;
      put(
        Math.cos(az) * reach * Math.cos(e) - Math.sin(az) * half,
        base + reach * Math.sin(lift - bend * 0.4) - Math.abs(half) * 0.25,
        Math.sin(az) * reach * Math.cos(e) + Math.cos(az) * half,
        vein ? "#eef0ea" : leafColor,
        vein ? 0.9 : 0.75,
      );
    }
    const soilColor = mix([98, 128, 134], [176, 138, 92], d);
    for (const [rad, a, j] of plant.soil)
      put(Math.cos(a) * rad * 1.05, (1 - rad * rad) * 0.14 - j * 0.07, Math.sin(a) * rad * 1.05, soilColor, 0.85);
    if (rain)
      for (const [x, y, z] of plant.drops) put(x, ((y - t * 0.7) % 1 + 1) % 1 * 2, z, "#7cc0cc", 0.9, 2);
    else if (watering)
      for (const [x, y, z] of plant.drops) put(x * 0.3, ((y - t * 0.9) % 1 + 1) % 1 * 0.45, z * 0.3, "#7cc0cc", 1, 2.4);
    ctx.globalAlpha = 1;
  };

  const label = soil == null ? "Plant waiting for a reading" : `Plant drawn from soil resistance ${soil.toFixed(0)}`;
  return <Canvas draw={draw} className="plant" label={label} />;
}
