import type { BaitData, Cell, MapData, PlayerCard, TeamData } from "./types";
import { calibrationSvg, esc, mapSvg, survivalSvg } from "./charts";

type View = "opponent" | "self" | "proof";
const state = { map: "", team: "", view: "opponent" as View, target: "" };
let data: BaitData;

const pct = (v: number | null) => (v === null ? "—" : `${Math.round(v * 100)}%`);
const INS = "insufficient evidence";

function badge(c: Cell): string {
  if (c.status === "replicated") return `<span class="badge ok" title="held-out series agree">held out ✓</span>`;
  if (c.status === "typical") return `<span class="badge">league-typical</span>`;
  return `<span class="badge warn" title="${esc(c.reason)}">${INS}</span>`;
}

/** A cell's numbers are only printed when it passes the evidence rule. */
function cellRow(c: Cell, first: string = c.label): string {
  if (!c.shown) return `<tr class="dim"><td>${esc(first)}</td><td colspan="3">${badge(c)}</td><td>${c.n}/${c.heldout.n}</td></tr>`;
  const arrow = c.direction > 0 ? "▲" : c.direction < 0 ? "▼" : "";
  return `<tr><td>${esc(first)}</td><td>${pct(c.rate)} ${arrow}</td><td>${pct(c.expected)}</td>
    <td>${c.heldout.k}/${c.heldout.n} (${pct(c.heldout.rate)})</td><td>${c.k}/${c.n}</td></tr>`;
}
const cellHead = (first: string) => `<thead><tr><th>${first}</th><th>Left ≤6s</th><th>League exp.</th><th>Held-out</th><th>n train/held</th></tr></thead>`;

function playerCard(p: PlayerCard, team: TeamData): string {
  const anchor = p.anchors[state.map];
  const site = anchor ? team.sites[anchor] : undefined;
  const fallback = p.cells.filter((c) => !c.shown).map((c) => {
    const tc = site?.cells.find((x) => x.family === c.family);
    return tc && tc.shown ? cellRow(tc, `${c.label} (team, ${anchor} anchors)`) : "";
  }).join("");
  const maps = Object.entries(p.maps).map(([m, n]) => `${esc(m)} ${n}`).join(" · ");
  return `<article class="panel card">
    <h3>${esc(p.name)}</h3><div class="sub">${esc(Object.keys(p.roles)[0] ?? "")} · ${anchor ? `usually anchors ${anchor} here · ` : ""}${p.n_series} series (${p.n_heldout_series} held out)</div>
    <div class="headline ${p.headline_status === "replicated" ? "" : "muted"}">${esc(p.headline)}</div>
    ${survivalSvg(p.cells)}
    <table>${cellHead("After … elsewhere (all maps)")}<tbody>${p.cells.map((c) => cellRow(c)).join("")}</tbody></table>
    ${fallback ? `<div class="muted" style="margin-top:8px">Team-level fallback where this player's own evidence is thin:</div><table><tbody>${fallback}</tbody></table>` : ""}
    <details><summary>Pooled over: ${maps}</summary><div class="muted">${p.evidence.map(esc).join(", ")}</div></details>
  </article>`;
}

function controls() {
  const maps = Object.keys(data.maps);
  const m = data.maps[state.map];
  const teams = Object.keys(m.teams).filter((t) => !data.focus_team.split(" + ").includes(t)).sort();
  if (!m.teams[state.team]) state.team = teams[0] ?? "";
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

function teamPanel(name: string, t: TeamData, m: MapData): string {
  if (!state.target || !t.recipes.some((r) => r.target === state.target)) state.target = t.recipes[0]?.target ?? "";
  const r = t.recipes.find((x) => x.target === state.target);
  const recipe = r ? `<div class="recipe">${esc(r.sentence)}</div>
    <table><thead><tr><th>Fake</th><th>Utility</th><th>Expected leavers</th><th>Per utility</th><th>Evidence</th></tr></thead><tbody>
    ${r.options.map((o) => `<tr class="${o.cell.shown ? "" : "dim"}"><td>${esc(o.label)} at ${o.fake_at}</td><td>${o.cost}</td>
      <td>${o.expected_leavers === null ? "—" : `${o.expected_leavers.toFixed(1)} / ${r.defenders.toFixed(1)}`}</td>
      <td>${o.per_cost === null ? "—" : o.per_cost.toFixed(2)}</td><td>${o.cell.shown ? (o.source === name ? badge(o.cell) : `<span class="badge">league pattern</span>`) : badge(o.cell)}</td></tr>`).join("")}
    </tbody></table>` : `<div class="muted">${INS}</div>`;
  const targets = t.recipes.map((x) => `<button data-t="${x.target}" class="${x.target === state.target ? "on" : ""}">Real hit: ${x.target}</button>`).join(" ");
  const sites = Object.entries(t.sites).map(([s, v]) => `<h3 style="margin:12px 0 4px">${s} anchors (${v.defenders_per_round}/round)</h3>
    <table>${cellHead("After … elsewhere")}<tbody>${v.cells.map((c) => cellRow(c)).join("")}</tbody></table>`).join("");
  return `<section class="panel"><h2>${esc(name)} on ${esc(state.map)}</h2>${mapSvg(m, state.target)}
      <h2 style="margin-top:14px">Fake recipe</h2><div>${targets}</div><div style="margin-top:10px">${recipe}</div>
      <h2 style="margin-top:14px">Team-level cards</h2>${sites}
      <p class="muted">${esc(data.rule.text)}</p></section>`;
}

function opponentView(m: MapData): string {
  const t = m.teams[state.team];
  if (!t) return `<section class="panel">${INS}</section>`;
  const cards = t.players.map((p) => data.players[p]).filter(Boolean)
    .sort((a, b) => Number(b.headline_status === "replicated") - Number(a.headline_status === "replicated"));
  return `${teamPanel(state.team, t, m)}<section><div class="cards">${cards.map((p) => playerCard(p, t)).join("")}</div></section>`;
}

function selfView(m: MapData): string {
  const names = data.focus_team.split(" + ");
  const own = names.map((n) => m.teams[n]).find(Boolean);
  const rows = m.selfscout.fakeability.map((f) => `<tr class="${f.fakeability === null ? "dim" : ""}"><td>${esc(f.name)}</td>
    <td>${f.fakeability === null ? `<span class="badge warn">${INS}</span>` : `${f.fakeability >= 0 ? "+" : ""}${Math.round(f.fakeability * 100)} pts`}</td><td>${f.n}</td></tr>`).join("");
  const cards = own ? own.players.map((p) => data.players[p]).filter(Boolean).map((p) => playerCard(p, own)).join("") : "";
  const ownSites = names.map((n) => [n, m.teams[n]] as const).filter(([, t]) => t)
    .map(([n, t]) => Object.entries(t!.sites).map(([s, v]) => `<h3 style="margin:12px 0 4px">${esc(n)}: ${s} anchors (${v.defenders_per_round}/round)</h3>
      <table>${cellHead("After … elsewhere")}<tbody>${v.cells.map((c) => cellRow(c)).join("")}</tbody></table>`).join("")).join("");
  return `<section class="panel"><h2>How fakeable is ${esc(data.focus_team)}?</h2>
      <p class="muted">"Left within 6s" after cheap utility elsewhere, minus the league-expected rate for the same situations, pooled over all maps. Only cells that pass the evidence rule count.</p>
      <table><thead><tr><th>Player</th><th>Fakeability</th><th>n</th></tr></thead><tbody>${rows}</tbody></table>
      ${mapSvg(m)}
      <h2 style="margin-top:14px">Team-level cards on ${esc(state.map)}</h2>${ownSites || `<div class="muted">${INS}</div>`}
      <p class="muted">${esc(data.rule.text)}</p></section>
    <section><div class="cards">${cards}</div></section>`;
}

function scoreRow(name: string, s: BaitData["summary"]["players"]): string {
  return `<tr><td>${name}</td><td>${s.differs_claims}</td><td>${pct(s.differs_replicated)}</td><td>${s.typical_claims}</td><td>${pct(s.typical_replicated)}</td><td>${s.shown}/${s.cells}</td></tr>`;
}

function proofView(m: MapData): string {
  const v = m.validation;
  const s = data.summary;
  return `<section class="panel"><h2>Held-out check: model (${esc(state.map)})</h2>
      <p class="muted">Trained on earlier series, tested on the latest ${v.n_test} exposures (split by series, forward in time).</p>
      <table><tbody>
        <tr><td>C-index (ranks who rotates first)</td><td>${v.c_index.model.toFixed(3)}</td><td class="muted">league baseline ${v.c_index.league_km.toFixed(3)}</td></tr>
        <tr><td>Brier @ 6s (lower is better)</td><td>${v.brier.model.toFixed(3)}</td><td class="muted">league ${v.brier.league_km.toFixed(3)} · global ${v.brier.global.toFixed(3)}</td></tr>
        <tr><td>Rounds / exposures</td><td>${m.n_rounds}</td><td class="muted">${m.n_records} defender-trigger records, ${m.n_triggers} triggers</td></tr>
      </tbody></table>
      <h2 style="margin-top:14px">Held-out check: cards (all maps)</h2>
      <table><thead><tr><th>Cells</th><th>"Differs" claims</th><th>replicated</th><th>"Typical" claims</th><th>replicated</th><th>shown</th></tr></thead><tbody>
      ${scoreRow("Players (pooled)", s.players)}${scoreRow("Team × site", s.team_sites)}</tbody></table>
      <p class="muted">${esc(data.rule.text)}</p></section>
    <section class="panel"><h2>Calibration: P(rotate ≤ 6s)</h2>${calibrationSvg(v.calibration)}</section>`;
}

/** Keep the URL in sync so a coach can share the exact view (map, opponent, view, data). */
function syncUrl() {
  const q = new URLSearchParams(location.search);
  q.set("view", state.view); q.set("map", state.map);
  if (state.view === "opponent" && state.team) q.set("team", state.team); else q.delete("team");
  history.replaceState(null, "", `${location.pathname}?${q.toString()}`);
}

function render() {
  controls();
  syncUrl();
  const m = data.maps[state.map];
  const app = document.getElementById("app")!;
  app.innerHTML = state.view === "opponent" ? opponentView(m) : state.view === "self" ? selfView(m) : proofView(m);
  app.querySelectorAll<HTMLButtonElement>("button[data-t]").forEach((b) => b.addEventListener("click", () => { state.target = b.dataset.t!; render(); }));
}

async function boot() {
  const q = new URLSearchParams(location.search);
  // Public builds ship synthetic data only (GRID licence forbids publishing real feeds).
  // Locally, `?data=real` still works if you have generated the git-ignored real file.
  const src = import.meta.env.PROD ? "synthetic" : (q.get("data") ?? "synthetic");
  data = await (await fetch(`/data/${src}/bait.json`)).json();
  if (import.meta.env.PROD && data.source !== "synthetic") {
    throw new Error("Refusing to render non-synthetic data in a production build.");
  }
  state.map = q.get("map") && data.maps[q.get("map")!] ? q.get("map")! : Object.keys(data.maps)[0];
  state.team = q.get("team") ?? "";
  if (q.get("view")) state.view = q.get("view") as View;
  document.getElementById("foot")!.textContent = data.source === "synthetic"
    ? "Demo on synthetic data (fictional map, teams and players). Real GRID data is not published (licence)."
    : "Built from official GRID esports data (aggregates only). Not endorsed by Riot Games. Local-only; never deploy this view.";
  render();
}
boot().catch((e: unknown) => {
  document.getElementById("app")!.textContent = `Could not load the data file (${String(e)}). For real data, run the pipeline first (see README).`;
});
