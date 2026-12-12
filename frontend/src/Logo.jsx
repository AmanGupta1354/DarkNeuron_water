// The product name and its mark: a water drop cut by three furrows.
export const NAME = "Furrow";

export function drawDrop(ctx, x, y, s) {
  ctx.lineWidth = s * 0.07;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(x, y - s * 0.48);
  ctx.bezierCurveTo(x + s * 0.12, y - s * 0.26, x + s * 0.34, y - s * 0.02, x + s * 0.34, y + s * 0.14);
  ctx.arc(x, y + s * 0.14, s * 0.34, 0, Math.PI);
  ctx.bezierCurveTo(x - s * 0.34, y - s * 0.02, x - s * 0.12, y - s * 0.26, x, y - s * 0.48);
  ctx.stroke();
  for (let i = 0; i < 3; i++) {
    const yy = y + s * (0.08 + i * 0.13);
    ctx.beginPath();
    ctx.moveTo(x - s * (0.24 - i * 0.05), yy);
    ctx.quadraticCurveTo(x, yy - s * 0.09, x + s * (0.24 - i * 0.05), yy);
    ctx.stroke();
  }
}
