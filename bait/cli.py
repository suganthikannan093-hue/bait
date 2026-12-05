"""`python -m bait demo` (synthetic) and `python -m bait real` (GRID data, local only)."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from . import cards as C
from .synthetic import make_league
from .triggers import rotation_records
from .survival import HazardModel
from .validate import evaluate, split_forward
from .zones import site_zones


def build(rounds, focus_team, out: Path, source: str, names: dict[str, str] | None = None,
          min_rounds: int = 150, all_triggers: bool = True) -> dict:
    """focus_team: a team id/name or a list of them (e.g. Cloud9 + Cloud9 GC)."""
    from .real import KNOWN_SITES
    names = names or {}
    focus = [focus_team] if isinstance(focus_team, str) else list(focus_team)
    by_map = defaultdict(list)
    for r in rounds:
        by_map[r.map].append(r)
    label = lambda t: names.get(t, t)
    result = {"source": source, "focus_team": " + ".join(label(t) for t in focus), "rule": C.RULE, "maps": {}}
    all_recs: list = []
    per_map = {}
    for map_name, rs in sorted(by_map.items()):
        if len(rs) < min_rounds or sum(1 for r in rs if r.plant) < 20:
            continue
        zones = site_zones(rs, known_sites=KNOWN_SITES.get(map_name.lower()))
        recs = [rec for r in rs for rec in rotation_records(r, zones, all_triggers=all_triggers)]
        for rec in recs:
            rec.player_name = rec.player_name or rec.player
        if len(recs) < 50:
            continue
        train, test = split_forward(recs)
        metrics, _ = evaluate(train, test)
        # league norm: same situation features, no team/player offsets, fitted on the earlier series only
        norm = HazardModel(groups=False).fit(train)
        for rec in recs:
            rec.expected = norm.p_rotate_by(rec, C.T)
        all_recs += recs
        per_map[map_name] = (rs, zones, recs, train, metrics)

    players = C.player_cards(all_recs, names)
    result["players"] = players
    team_cells_all = []
    for map_name, (rs, zones, recs, train, metrics) in per_map.items():
        by_team = defaultdict(list)
        for rec in recs:
            by_team[rec.team].append(rec)
        teams = {}
        for tid, trs in sorted(by_team.items()):
            sites = C.team_site_cards(trs)
            team_cells_all += [c for s in sites.values() for c in s["cells"]]
            pids = sorted({r.player for r in trs}, key=lambda p: -sum(1 for r in trs if r.player == p))
            teams[label(tid)] = {"players": [p for p in pids if sum(1 for r in trs if r.player == p) >= 10],
                                 "sites": sites, "recipes": C.fake_recipes(trs, recs, zones, label(tid))}
        focus_pids = sorted({r.player for r in recs if r.team in focus})
        pts = [(s.x, s.y) for r in rs[:400] for tr in r.tracks.values() for s in tr]
        result["maps"][map_name] = {
            "zones": [{"name": z.name, "cx": z.cx, "cy": z.cy, "radius": z.radius, "hull": z.hull,
                       "n_plants": z.n_plants} for z in zones],
            "density": C.density(pts),
            "league": C.league_rates(train),
            "validation": metrics,
            "n_records": len(recs), "n_rounds": len(rs),
            "teams": teams,
            "selfscout": {"team": result["focus_team"],
                          "fakeability": C.fakeability([players[p] for p in focus_pids if p in players])},
            "n_triggers": len({(r.series_id, r.game_id, r.round, r.trigger, r.trigger_zone, round(r.trigger_t, 1)) for r in recs}),
            "n_rotations": sum(1 for r in recs if r.event),
            "n_interval": sum(1 for r in recs if r.event and r.interval),
        }
    result["summary"] = {"players": C.replication_summary([c for p in players.values() for c in p["cells"]]),
                         "team_sites": C.replication_summary(team_cells_all),
                         "players_with_claim": sum(1 for p in players.values() if p["headline_status"] == "replicated"),
                         "n_players": len(players)}
    out.mkdir(parents=True, exist_ok=True)
    (out / "bait.json").write_text(json.dumps(result, indent=1))
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bait")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run the full pipeline on synthetic data")
    d.add_argument("--out", default="web/public/data/synthetic")
    d.add_argument("--series", type=int, default=120)
    d.add_argument("--patch", help="only analyze synthetic matches on this patch (e.g. 9.10)")
    rl = sub.add_parser("real", help="run on local GRID data (outputs stay git-ignored)")
    rl.add_argument("--team", default="Cloud9")
    rl.add_argument("--out", default="out/real")
    rl.add_argument("--limit", type=int, default=0)
    rl.add_argument("--workers", type=int, default=6)
    rl.add_argument("--no-low-rate", action="store_true", help="drop 1 Hz VCT Americas 2025 series")
    a = ap.parse_args(argv)
    if a.cmd == "demo":
        rounds, _, _ = make_league(n_series=a.series)
        if a.patch is not None:
            rounds = [r for r in rounds if r.patch == a.patch]
        res = build(rounds, "Cloud9", Path(a.out), "synthetic", min_rounds=0)
    else:
        from .real import load_rounds, team_names
        from .grid_reader import data_dir
        rounds, errors, n_series = load_rounds(a.limit, workers=a.workers, include_low_rate=not a.no_low_rate)
        print(f"series={n_series} rounds={len(rounds)} errors={len(errors)}")
        for e in errors[:10]:
            print("  ", e)
        names = team_names(data_dir())
        focus = [tid for tid, n in names.items() if n.startswith(a.team)]
        res = build(rounds, focus, Path(a.out), "grid", names)
    for m, v in res["maps"].items():
        val = v["validation"]
        print(f"{m}: triggers={v.get('n_triggers')} rotations={v.get('n_rotations')} rounds={v['n_rounds']} records={v['n_records']} "
              f"C-index model={val['c_index']['model']:.3f} vs league={val['c_index']['league_km']:.3f}; "
              f"Brier@6s model={val['brier']['model']:.3f} league={val['brier']['league_km']:.3f} "
              f"global={val['brier']['global']:.3f}")
    print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    main()
