"""`python -m bait demo` (synthetic) and `python -m bait real` (GRID data, local only)."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from . import cards as C
from .synthetic import make_league
from .triggers import rotation_records
from .validate import evaluate, split_forward
from .zones import site_zones


def build(rounds, focus_team: str, out: Path, source: str) -> dict:
    by_map = defaultdict(list)
    for r in rounds:
        by_map[r.map].append(r)
    result = {"source": source, "focus_team": focus_team, "maps": {}}
    for map_name, rs in by_map.items():
        zones = site_zones(rs)
        recs = [rec for r in rs for rec in rotation_records(r, zones)]
        train, test = split_forward(recs)
        metrics, _ = evaluate(train, test)
        league = C.league_rates(train)
        teams = sorted({r.team for r in recs})
        team_cards = {t: C.player_cards(train, test, t, map_name) for t in teams}
        pts = [(s.x, s.y) for r in rs[:400] for tr in r.tracks.values() for s in tr]
        result["maps"][map_name] = {
            "zones": [{"name": z.name, "cx": z.cx, "cy": z.cy, "radius": z.radius, "hull": z.hull,
                       "n_plants": z.n_plants} for z in zones],
            "density": C.density(pts),
            "league": league,
            "validation": metrics,
            "n_records": len(recs), "n_rounds": len(rs),
            "teams": {t: {"cards": cs, "recipes": C.fake_recipes(cs, zones)} for t, cs in team_cards.items()},
            "selfscout": {"team": focus_team, "fakeability": C.fakeability(team_cards.get(focus_team, []), league)},
        }
    out.mkdir(parents=True, exist_ok=True)
    (out / "bait.json").write_text(json.dumps(result, indent=1))
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bait")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run the full pipeline on synthetic data")
    d.add_argument("--out", default="web/public/data/synthetic")
    d.add_argument("--series", type=int, default=120)
    rl = sub.add_parser("real", help="run on local GRID data (outputs stay git-ignored)")
    rl.add_argument("--team", default="Cloud9")
    rl.add_argument("--out", default="out/real")
    rl.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)
    if a.cmd == "demo":
        rounds, _, _ = make_league(n_series=a.series)
        res = build(rounds, "Cloud9", Path(a.out), "synthetic")
    else:
        from .grid_reader import data_dir, read_series
        files = sorted((data_dir() / "val").glob("events_*_grid.jsonl.zst"))
        if a.limit:
            files = files[: a.limit]
        rounds = [r for f in files for r in read_series(f)]
        res = build(rounds, a.team, Path(a.out), "grid")
    for m, v in res["maps"].items():
        val = v["validation"]
        print(f"{m}: rounds={v['n_rounds']} records={v['n_records']} "
              f"C-index model={val['c_index']['model']:.3f} vs league={val['c_index']['league_km']:.3f}; "
              f"Brier@6s model={val['brier']['model']:.3f} league={val['brier']['league_km']:.3f} "
              f"global={val['brier']['global']:.3f}")


if __name__ == "__main__":
    main()
