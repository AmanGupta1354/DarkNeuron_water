// One small point renderer used by the logo, showroom, plant portrait and chat.
import { useEffect, useRef } from "react";

export const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
export const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));

export function seeded(seed) {
  let s = seed;
  return () => ((s = (s * 16807) % 2147483647) - 1) / 2147483646;
}

/** Full-size canvas that calls draw(ctx, width, height, seconds) while on screen. */
export function Canvas({ draw, className, label, ...rest }) {
  const ref = useRef(null);
  const latest = useRef(draw);
  latest.current = draw;
  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas.getContext("2d");
    let frame, visible = true;
    const io = new IntersectionObserver(([e]) => (visible = e.isIntersecting));
    io.observe(canvas);
    const loop = (ms) => {
      const w = canvas.clientWidth, h = canvas.clientHeight;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      if (visible && w && h) {
        if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
          canvas.width = Math.round(w * dpr);
          canvas.height = Math.round(h * dpr);
        }
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        latest.current(ctx, w, h, calm() ? 0 : ms / 1000);
      }
      frame = requestAnimationFrame(loop);
    };
    frame = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(frame);
      io.disconnect();
    };
  }, []);
  return <canvas ref={ref} className={className} role={label ? "img" : "presentation"} aria-label={label} {...rest} />;
}
