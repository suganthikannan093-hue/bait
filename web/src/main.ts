import type { BaitData, Card, MapData } from "./types";
import { calibrationSvg, esc, mapSvg, survivalSvg } from "./charts";

type View = "opponent" | "self" | "proof";
const state = { map: "", team: "", view: "opponent" as View, target: "" };
let data: BaitData;

const pct = (v: number) => `${Math.round(v * 100)}%`;

function held(r: boolean | null): string {
  if (r === null) return `<span class="badge">held-out: too few</span>`;
  return r ? `<span class="badge ok">held out ✓</span>` : `<span class="badge bad">did not replicate</span>`;
}

function cardHtml(c: Card): string {
  const rows = c.triggers.map((t) => `<tr><td>${esc(t.label)}</td><td>${t.enough ? pct(t.rate) : "—"}</td><td>${t.k}/${t.n}</td>
    <td>${pct(t.ci[0])}–${pct(t.ci[1])}</td><td>${t.heldout.n ? `${t.heldout.k}/${t.heldout.n}` : "—"}</td></tr>`).join("");
  const best = c.triggers.find((t) => t.trigger === c.best);
  return `<article class="panel card">
    <h3>${esc(c.name)}</h3><div class="sub">${esc(c.role)} · anchors ${c.anchor} (${pct(c.anchor_share)} of defence rounds)</div>
    <div class="headline">${esc(c.headline)}</div>
    ${best ? held(best.heldout.replicated) : ""}
    ${c.discipline ? `<span class="badge">ignores ${esc(c.discipline.label)}: stays ${pct(c.discipline.stay_rate)} (n=${c.discipline.n})</span>` : ""}
    ${survivalSvg(c.triggers)}
    <table><thead><tr><th>Trigger elsewhere</th><th>Left ≤6s</th><th>k/n</th><th>95% CI</th><th>Held-out</th></tr></thead><tbody>${rows}</tbody></table>
    <details><summary>Rounds behind this card (${c.evidence.length}) — pull the VODs</summary><div class="muted">${c.evidence.map(esc).join(", ")}</div></details>
  </article>`;
}

function controls() {
  const maps = Object.keys(data.maps);
  const m = data.maps[state.map];
  const teams = Object.keys(m.teams).filter((t) => t !== data.focus_team);
  const nav = document.getElementById("controls")!;
  const opt = (v: string, cur: string) => `<option ${v === cur ? "selected" : ""}>${esc(v)}</option>`;
  nav.innerHTML = `
    <button data-v="opponent" class="${state.view === "opponent" ? "on" : ""}">Scout opponent</button>
    <button data-v="self" class="${state.view === "self" ? "on" : ""}">Self-scout ${esc(data.focus_team)}</button>
    <button data-v="proof" class="${state.view === "proof" ? "on" : ""}">Does it hold up?</button>
    <select id="map">${maps.map((x) => opt(x, state.map)).join("")}</select>
    ${state.view === "opponent" ? `<select id="team">${teams.map((x) => opt(x, state.team)).join("")}</select>` : ""}`;
  nav.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { state.view = b.dataset.v as View; render(); }));
  nav.querySelector<HTMLSelectElement>("#map")!.addEventListener("change", (e) => { state.map = (e.target as HTMLSelectElement).value; render(); });
  nav.querySelector<HTMLSelectElement>("#team")?.addEventListener("change", (e) => { state.team = (e.target as HTMLSelectElement).value; render(); });
}

function opponentView(m: MapData): string {
  const t = m.teams[state.team];
  if (!state.target || !t.recipes.some((r) => r.target === state.target)) state.target = t.recipes[0]?.target ?? "";
  const r = t.recipes.find((x) => x.target === state.target);
  const recipe = r ? `<div class="recipe">${esc(r.sentence)}</div>
    <table><thead><tr><th>Trigger at ${r.fake_at}</th><th>Utility</th><th>Expected leavers</th><th>Per utility</th></tr></thead><tbody>
    ${r.options.map((o) => `<tr><td>${esc(o.label)}</td><td>${o.cost}</td><td>${o.expected_leavers.toFixed(1)} / ${r.defenders}</td><td>${o.per_cost.toFixed(2)}</td></tr>`).join("")}
    </tbody></table>
    <div class="muted">${r.best.evidence.map((e) => `${esc(e.name)} ${pct(e.rate)} (n=${e.n})`).join(" · ")}</div>` : `<div class="muted">Not enough rounds for a recipe.</div>`;
  const targets = t.recipes.map((x) => `<button data-t="${x.target}" class="${x.target === state.target ? "on" : ""}">Real hit: ${x.target}</button>`).join(" ");
  return `<section class="panel"><h2>${esc(state.team)} on ${esc(state.map)}</h2>${mapSvg(m, state.target)}
      <h2 style="margin-top:14px">Fake recipe</h2><div>${targets}</div><div style="margin-top:10px">${recipe}</div></section>
    <section><div class="cards">${t.cards.map(cardHtml).join("")}</div></section>`;
}

function selfView(m: MapData): string {
  const own = m.teams[data.focus_team];
  const rows = m.selfscout.fakeability.map((f) => `<tr><td>${esc(f.name)}</td><td>${f.anchor}</td><td>${f.fakeability >= 0 ? "+" : ""}${Math.round(f.fakeability * 100)} pts</td><td>${f.n}</td></tr>`).join("");
  return `<section class="panel"><h2>How fakeable is ${esc(data.focus_team)}?</h2>
      <p class="muted">Lift in "left within 6s" after cheap utility (1–2) elsewhere, against the league rate for the same trigger. Higher = easier to bait.</p>
      <table><thead><tr><th>Player</th><th>Anchor</th><th>Fakeability</th><th>n</th></tr></thead><tbody>${rows}</tbody></table>
      ${mapSvg(m)}</section>
    <section><div class="cards">${(own?.cards ?? []).map(cardHtml).join("")}</div></section>`;
}

function proofView(m: MapData): string {
  const v = m.validation;
  return `<section class="panel"><h2>Held-out check</h2>
      <p class="muted">Trained on earlier series, tested on the latest ${v.n_test} exposures (split by series, forward in time).</p>
      <table><tbody>
        <tr><td>C-index (ranks who rotates first)</td><td>${v.c_index.model.toFixed(3)}</td><td class="muted">league baseline ${v.c_index.league_km.toFixed(3)}</td></tr>
        <tr><td>Brier @ 6s (lower is better)</td><td>${v.brier.model.toFixed(3)}</td><td class="muted">league ${v.brier.league_km.toFixed(3)} · global ${v.brier.global.toFixed(3)}</td></tr>
        <tr><td>Rounds / exposures</td><td>${m.n_rounds}</td><td class="muted">${m.n_records} defender-trigger records</td></tr>
      </tbody></table></section>
    <section class="panel"><h2>Calibration: P(rotate ≤ 6s)</h2>${calibrationSvg(v.calibration)}</section>`;
}

function render() {
  controls();
  const m = data.maps[state.map];
  const app = document.getElementById("app")!;
  app.innerHTML = state.view === "opponent" ? opponentView(m) : state.view === "self" ? selfView(m) : proofView(m);
  app.querySelectorAll<HTMLButtonElement>("button[data-t]").forEach((b) => b.addEventListener("click", () => { state.target = b.dataset.t!; render(); }));
}

async function boot() {
  const src = new URLSearchParams(location.search).get("data") ?? "synthetic";
  data = await (await fetch(`/data/${src}/bait.json`)).json();
  state.map = Object.keys(data.maps)[0];
  state.team = Object.keys(data.maps[state.map].teams).find((t) => t !== data.focus_team) ?? "";
  document.getElementById("foot")!.textContent = data.source === "synthetic"
    ? "Synthetic demo data (fictional map, teams and players). Real numbers come from GRID data, which is never redistributed."
    : "Built from official GRID esports data (aggregates only). Not endorsed by Riot Games.";
  render();
}
boot();
