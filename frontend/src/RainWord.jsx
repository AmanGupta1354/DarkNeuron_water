// Rain falls from the navbar; the drop mark and the product name take shape out of it
// together, and the rain stops once they are whole.
import { useRef } from "react";
import { NAME, drawDrop } from "./Logo.jsx";
import { Canvas, calm, clamp, seeded } from "./points.jsx";

const START = 0.3; // seconds: the water has reached the word
const FORM = 2.2; // seconds for the word to take shape
const WATER = "#e4f6f8";
const SLANT = 0.08; // sideways drift per pixel fallen

const ease = (v) => v * v * (3 - 2 * v);

function paintBrand(g, m) {
  g.fillStyle = g.strokeStyle = WATER;
  drawDrop(g, m.drop.x, m.drop.y, m.drop.size);
  g.font = m.font;
  g.textBaseline = "middle";
  g.textAlign = "center";
  g.fillText(NAME, m.word.x, m.word.y);
}

/** Points inside the shapes where water gathers first; each grows into the shape around it. */
function seedPoints(w, h, m) {
  const off = document.createElement("canvas");
  off.width = w;
  off.height = h;
  const g = off.getContext("2d");
  paintBrand(g, m);
  const data = g.getImageData(0, 0, w, h).data;
  const rand = seeded(53);
  const step = Math.max(3, Math.round(m.size / 16));
  const seeds = [];
  for (let y = 0; y < h; y += step)
    for (let x = 0; x < w; x += step)
      if (data[(y * w + x) * 4 + 3] > 100) {
        seeds.push({ x, y, jitter: rand() * 0.09 });
      }
  const ys = seeds.map((d) => d.y);
  const low = Math.max(...ys), high = Math.min(...ys);
  for (const d of seeds) {
    const rise = (low - d.y) / (low - high || 1); // 0 at the foot of the letters, 1 at the top
    d.at = rise * 0.6 + d.jitter + Math.sin(d.x * 0.045) * 0.025 + 0.025;
  }
  return seeds;
}

export default function RainWord() {
  const slot = useRef(null);
  const dropSlot = useRef(null);
  const wordSlot = useRef(null);
  const sim = useRef({ born: null, last: 0, due: 0, drops: [], splashes: [], key: "", seeds: [] });
  const layerRef = useRef(null);
  const shape = useRef(null);

  const draw = (ctx, w, h, t) => {
    const s = sim.current;
    const base = ctx.canvas.getBoundingClientRect();
    const box = slot.current.getBoundingClientRect();
    const nav = document.querySelector("header")?.getBoundingClientRect();
    const size = parseFloat(getComputedStyle(wordSlot.current).fontSize);
    const font = `${size}px Marcellus`;
    const dr = dropSlot.current.getBoundingClientRect();
    const wr = wordSlot.current.getBoundingClientRect();
    const metrics = {
      size,
      font,
      drop: { x: dr.left - box.left + dr.width / 2, y: dr.top - box.top + dr.height / 2, size: dr.height * 0.96 },
      word: { x: wr.left - box.left + wr.width / 2, y: wr.top - box.top + wr.height / 2 },
    };
    const bw = Math.ceil(box.width), bh = Math.ceil(box.height);
    const left = box.left - base.left, top = box.top - base.top;
    s.born ??= t;
    const still = calm();
    const age = still ? Infinity : t - s.born;
    const p = clamp((age - START) / FORM);
    const dt = Math.min(Math.max(t - s.last, 0), 0.05);
    s.last = t;

    if (s.key !== `${bw}x${bh}`) {
      s.key = `${bw}x${bh}`;
      s.seeds = seedPoints(bw, bh, metrics);
    }

    // the word, on its own layer so the water can shape and ripple it
    layerRef.current ??= document.createElement("canvas");
    const layer = layerRef.current;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (layer.width !== Math.round(bw * dpr) || layer.height !== Math.round(bh * dpr)) {
      layer.width = Math.round(bw * dpr);
      layer.height = Math.round(bh * dpr);
    }
    const g = layer.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.globalCompositeOperation = "source-over";
    g.clearRect(0, 0, bw, bh);
    g.fillStyle = WATER;
    if (p >= 1) paintBrand(g, metrics);
    else if (p > 0) {
      g.beginPath();
      for (const seed of s.seeds) {
        const grown = ease(clamp((p - seed.at) / 0.24));
        if (!grown) continue;
        const r = grown * size * 0.078;
        g.moveTo(seed.x + r, seed.y);
        g.arc(seed.x, seed.y, r, 0, Math.PI * 2);
      }
      g.fill();
      // keep only the water that falls inside the drop and the letters
      g.globalCompositeOperation = "destination-in";
      shape.current ??= document.createElement("canvas");
      const mask = shape.current;
      mask.width = layer.width;
      mask.height = layer.height;
      const mg = mask.getContext("2d");
      mg.setTransform(dpr, 0, 0, dpr, 0, 0);
      paintBrand(mg, metrics);
      g.drawImage(mask, 0, 0, bw, bh);
    }

    ctx.clearRect(0, 0, w, h);
    ctx.save();
    ctx.shadowColor = "rgba(8,24,32,.5)";
    ctx.shadowBlur = 16;
    const ripple = (1 - ease(p)) * size * 0.04;
    if (ripple < 0.2) ctx.drawImage(layer, left, top, bw, bh);
    else
      for (let y = 0; y < bh; y += 2) {
        const settled = clamp((y / bh - (1 - p)) * 1.6); // the foot settles first
        const dx = Math.sin(y * 0.07 + t * 4) * ripple * (1 - settled * 0.8);
        ctx.drawImage(layer, 0, y * dpr, layer.width, 2 * dpr, left + dx, top + y, bw, 2);
      }
    ctx.restore();
    if (still || !nav) return;

    // rain: from the navbar to the foot of the logo, about as wide as the logo
    const sky = nav.bottom - base.top - 6;
    const ground = top + bh * 0.92;
    const mid = left + bw / 2;
    const half = Math.min(bw * 0.62, w * 0.49);
    s.due += dt * 460 * clamp((0.95 - p) * 5); // thins out as the logo completes
    while (s.due >= 1) {
      s.due -= 1;
      const off = Math.random() * 2 - 1;
      s.drops.push({
        x: mid + off * half - (ground - sky) * SLANT * 0.5,
        y: sky,
        end: ground - Math.random() * bh * 0.35,
        speed: 1000 + Math.random() * 400,
        length: 12 + Math.random() * 18,
        alpha: (0.3 + Math.random() * 0.5) * clamp((1 - Math.abs(off)) * 3.5), // soft sides
      });
    }
    ctx.lineCap = "round";
    ctx.strokeStyle = WATER;
    ctx.lineWidth = 1.2;
    s.drops = s.drops.filter((d) => {
      d.y += d.speed * dt;
      d.x += d.speed * dt * SLANT;
      if (d.y >= d.end) {
        if (Math.random() < 0.35) s.splashes.push({ x: d.x, y: d.end, age: 0, alpha: d.alpha });
        return false;
      }
      const tail = Math.max(d.y - d.length, sky);
      ctx.globalAlpha = d.alpha * clamp((d.y - sky) / 40);
      ctx.beginPath();
      ctx.moveTo(d.x - (d.y - tail) * SLANT, tail);
      ctx.lineTo(d.x, d.y);
      ctx.stroke();
      return true;
    });
    ctx.lineWidth = 1;
    s.splashes = s.splashes.filter((d) => {
      d.age += dt;
      const u = d.age / 0.25;
      if (u >= 1) return false;
      ctx.globalAlpha = d.alpha * (1 - u);
      ctx.beginPath();
      ctx.ellipse(d.x, d.y, 2 + u * 9, 0.8 + u * 2.4, 0, 0, Math.PI * 2);
      ctx.stroke();
      return true;
    });
    ctx.globalAlpha = 1;
  };

  return (
    <>
      <div ref={slot} className="brandline" role="img" aria-label={NAME}>
        <span ref={dropSlot} className="drop-slot" />
        <span ref={wordSlot} className="word-slot">{NAME}</span>
      </div>
      <Canvas draw={draw} className="rain" />
    </>
  );
}
