// Slow rolling ground made of scattered points, behind the chat.
import { useMemo } from "react";
import { Canvas, clamp, seeded } from "./points.jsx";

export default function PointField() {
  const pts = useMemo(() => {
    const r = seeded(41);
    return Array.from({ length: 6000 }, () => [r() * 14 - 7, 1 + r() * 11]);
  }, []);
  const draw = (ctx, w, h, t) => {
    ctx.clearRect(0, 0, w, h);
    for (const [x, z] of pts) {
      const y = 1.25 + Math.sin(x * 0.9 + t * 0.35) * 0.28 + Math.cos(z * 0.8 - t * 0.25) * 0.32;
      ctx.globalAlpha = clamp(1.1 - z / 13);
      ctx.fillStyle = y < 1.1 ? "#c8a96a" : "#7cc0cc";
      const s = Math.max(1.2, 9 / z);
      ctx.fillRect(w / 2 + (x * h * 0.8) / z, h * 0.3 + (y * h * 0.8) / z, s, s);
    }
    ctx.globalAlpha = 1;
  };
  return <Canvas draw={draw} className="pointfield" />;
}
