import type { Cell, MapData, Pt } from "./types";

const PALETTE = ["#4aa3ff", "#f2cc60", "#3fd1c5", "#c297ff", "#ff8a65"];
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]!));

/** Original map art: log-density of observed positions plus plant-derived site zones (no Riot assets). */
export function mapSvg(m: MapData, highlight?: string): string {
  const { bins, bounds, cells } = m.density;
  const [x0, y0, x1, y1] = bounds;
  const W = 360, H = 360, cw = W / bins, ch = H / bins;
  const sx = (x: number) => ((x - x0) / (x1 - x0)) * W;
  const sy = (y: number) => H - ((y - y0) / (y1 - y0)) * H;
  let rects = "";
  cells.forEach((col, i) => col.forEach((v, j) => {
    if (v > 0) rects += `<rect x="${(i * cw).toFixed(1)}" y="${(H - (j + 1) * ch).toFixed(1)}" width="${cw.toFixed(1)}" height="${ch.toFixed(1)}" fill="#8b949e" opacity="${(0.08 + (v / 100) * 0.6).toFixed(2)}"/>`;
  }));
  const zones = m.zones.map((z) => {
    const r = (z.radius / (x1 - x0)) * W;
    const on = z.name === highlight;
    return `<circle cx="${sx(z.cx)}" cy="${sy(z.cy)}" r="${r}" fill="${on ? "#4aa3ff33" : "none"}" stroke="${on ? "#4aa3ff" : "#e6edf3"}" stroke-dasharray="4 3"/>
      <text x="${sx(z.cx)}" y="${sy(z.cy) + 6}" text-anchor="middle" font-size="18" font-weight="700" fill="#e6edf3">${z.name}</text>`;
  }).join("");
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Map outline from player-position density with site zones">${rects}${zones}</svg>`;
}

/** "% still on site" vs seconds after the trigger, one line per trigger type. */
export function survivalSvg(trigs: Cell[], mark = 6): string {
  const W = 320, H = 150, L = 34, B = 22, T = 8, R = 8;
  const tmax = 20;
  const x = (t: number) => L + (t / tmax) * (W - L - R);
  const y = (s: number) => T + (1 - s) * (H - T - B);
  const lines = trigs.filter((t) => t.shown && t.curve).map((t, i) => {
    let d = "";
    let prev: Pt | null = null;
    for (const p of t.curve!) {
      if (!prev) d += `M${x(p.t)},${y(p.s)}`;
      else d += `H${x(p.t)}V${y(p.s)}`;
      prev = p;
    }
    return `<path d="${d}" fill="none" stroke="${PALETTE[i % PALETTE.length]}" stroke-width="2"/>`;
  }).join("");
  const legend = trigs.filter((t) => t.shown && t.curve).map((t, i) =>
    `<span class="badge" style="color:${PALETTE[i % PALETTE.length]};border-color:${PALETTE[i % PALETTE.length]}">${esc(t.label)}</span>`).join("");
  const ticks = [0, 5, 10, 15, 20].map((t) => `<text x="${x(t)}" y="${H - 6}" font-size="10" text-anchor="middle" fill="#8b949e">${t}s</text>`).join("");
  const yt = [0, 0.5, 1].map((s) => `<text x="${L - 4}" y="${y(s) + 3}" font-size="10" text-anchor="end" fill="#8b949e">${s * 100}%</text>`).join("");
  return `<div>${legend}</div><svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Share still on site after trigger">
    <line x1="${x(mark)}" x2="${x(mark)}" y1="${T}" y2="${H - B}" stroke="#d29922" stroke-dasharray="3 3"/>
    <text x="${x(mark) + 3}" y="${T + 10}" font-size="10" fill="#d29922">${mark}s</text>
    ${lines}${ticks}${yt}</svg>`;
}

export function calibrationSvg(rows: { predicted: number; observed: number }[]): string {
  const W = 300, H = 300, P = 30;
  const s = (v: number) => P + v * (W - 2 * P);
  const pts = rows.map((r) => `<circle cx="${s(r.predicted)}" cy="${H - s(r.observed)}" r="5" fill="#4aa3ff"/>`).join("");
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Calibration: predicted vs observed">
    <line x1="${s(0)}" y1="${H - s(0)}" x2="${s(1)}" y2="${H - s(1)}" stroke="#8b949e" stroke-dasharray="4 4"/>
    ${pts}<text x="${W / 2}" y="${H - 6}" text-anchor="middle" font-size="11" fill="#8b949e">predicted P(rotate ≤ 6s)</text>
    <text x="10" y="${H / 2}" font-size="11" fill="#8b949e" transform="rotate(-90 10 ${H / 2})" text-anchor="middle">observed</text></svg>`;
}

export { esc };
