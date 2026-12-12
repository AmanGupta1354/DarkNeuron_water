// Plays public/landscape.mp4. Until that file exists, a drawn field landscape is shown.
import { useState } from "react";
import { Canvas, calm, seeded } from "./points.jsx";

function ridge(ctx, w, base, amp, seed, color) {
  const rand = seeded(seed);
  ctx.beginPath();
  ctx.moveTo(0, base);
  for (let i = 0; i <= 24; i++)
    ctx.lineTo((i / 24) * w, base - amp * (0.35 + 0.65 * rand()) * Math.sin(0.4 + (i / 24) * 2.3));
  ctx.lineTo(w, base);
  ctx.closePath();
  ctx.fillStyle = color;
  ctx.fill();
}

function paint(ctx, w, h, t) {
  const horizon = h * 0.52;
  const sky = ctx.createLinearGradient(0, 0, 0, horizon);
  sky.addColorStop(0, "#5d6f75");
  sky.addColorStop(1, "#c3ccc6");
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, w, horizon);

  const rand = seeded(11);
  for (let i = 0; i < 26; i++) {
    const x = ((rand() * w * 1.4 + t * (3 + rand() * 6)) % (w * 1.4)) - w * 0.2;
    const y = rand() * horizon * 0.7;
    const r = w * (0.08 + rand() * 0.12);
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, "rgba(226,231,228,.22)");
    g.addColorStop(1, "rgba(226,231,228,0)");
    ctx.fillStyle = g;
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
  }

  ridge(ctx, w, horizon + 2, h * 0.11, 3, "#7d8f8b");
  ridge(ctx, w, horizon + h * 0.03, h * 0.07, 5, "#4f6660");

  // fields: strips running to one vanishing point
  const vx = w * 0.62;
  const tones = ["#55693c", "#6f7f45", "#8c8a52", "#3f5636", "#a38f5a", "#4c6340", "#677a41"];
  ctx.fillStyle = "#4a5f3a";
  ctx.fillRect(0, horizon + h * 0.02, w, h);
  for (let i = 0; i < 16; i++) {
    const a = -w * 1.2 + i * w * 0.22;
    ctx.beginPath();
    ctx.moveTo(vx, horizon + h * 0.015);
    ctx.lineTo(a, h);
    ctx.lineTo(a + w * 0.22, h);
    ctx.closePath();
    ctx.fillStyle = tones[i % tones.length];
    ctx.fill();
    ctx.strokeStyle = "rgba(20,30,22,.22)";
    for (let k = 1; k < 5; k++) {
      ctx.beginPath();
      ctx.moveTo(vx, horizon + h * 0.015);
      ctx.lineTo(a + (w * 0.22 * k) / 5, h);
      ctx.stroke();
    }
  }
  // water channel with moving glints
  ctx.beginPath();
  ctx.moveTo(vx, horizon + h * 0.02);
  ctx.lineTo(w * 0.2, h);
  ctx.lineTo(w * 0.29, h);
  ctx.closePath();
  ctx.fillStyle = "#4d7f8c";
  ctx.fill();
  for (let i = 0; i < 40; i++) {
    const p = (rand() + t * 0.04) % 1;
    const y = horizon + h * 0.02 + p * p * (h - horizon);
    const f = (y - horizon) / (h - horizon);
    ctx.fillStyle = "rgba(220,238,238,.55)";
    ctx.fillRect(vx + (w * 0.245 - vx) * f + (rand() - 0.5) * w * 0.06 * f, y, 2 + 10 * f, 1);
  }
  const haze = ctx.createLinearGradient(0, horizon - h * 0.05, 0, horizon + h * 0.16);
  haze.addColorStop(0, "rgba(195,204,198,0)");
  haze.addColorStop(0.35, "rgba(195,204,198,.55)");
  haze.addColorStop(1, "rgba(195,204,198,0)");
  ctx.fillStyle = haze;
  ctx.fillRect(0, horizon - h * 0.05, w, h * 0.21);
}

export default function Landscape() {
  const [video, setVideo] = useState("loading");
  return (
    <div className="landscape" aria-hidden="true">
      {video !== "ready" && <Canvas draw={paint} />}
      {video !== "missing" && (
        <video src="/landscape.mp4" autoPlay={!calm()} preload="auto" muted loop playsInline
          onCanPlay={() => setVideo("ready")} onError={() => setVideo("missing")}
          style={{ opacity: video === "ready" ? 1 : 0 }} />
      )}
    </div>
  );
}
