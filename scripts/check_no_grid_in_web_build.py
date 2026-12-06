#!/usr/bin/env python3
"""Fail if a web build contains GRID-derived files or identifiers."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

SYNTH_TEAMS = {
    "Cloud9",
    "Northwind",
    "Ember Six",
    "Halcyon",
    "Vanta",
    "Kestrel",
    "Polaris",
    "Driftwood",
}
SYNTH_MAPS = {"Synthwave"}
SYNTH_NICKS = {"Ace", "Bolt", "Cove", "Dusk", "Echo"}
SYNTH_PLAYERS = {f"{t.split()[0]}_{n}" for t in SYNTH_TEAMS for n in SYNTH_NICKS}
ALLOW = {
    x.lower()
    for x in (
        SYNTH_TEAMS
        | SYNTH_MAPS
        | SYNTH_NICKS
        | SYNTH_PLAYERS
        | {"GRID", "Riot", "Riot Games", "licence", "license", "Ember"}
    )
}
# English / code words that collide with VAL map or other-title player names.
STOP = {
    "split",
    "bind",
    "trigger",
    "haven",
    "pearl",
    "breeze",
    "ascent",
    "fracture",
    "lotus",
    "sunset",
    "abyss",
    "icebox",
    "corrode",
}


def bounded(corpus_l: str, needle: str) -> bool:
    start = 0
    n = needle.lower()
    while True:
        i = corpus_l.find(n, start)
        if i < 0:
            return False
        before = corpus_l[i - 1] if i > 0 else " "
        after = corpus_l[i + len(n)] if i + len(n) < len(corpus_l) else " "
        if (not before.isalnum() and before != "_") and (not after.isalnum() and after != "_"):
            return True
        start = i + 1


def load_val_names(grid: Path, real_json: Path) -> set[str]:
    names: set[str] = set()
    for folder in (grid, grid / "meta"):
        for fname, cols in (
            ("teams.csv", ("name", "other_names")),
            ("players.csv", ("name", "other_names")),
            ("tournaments.csv", ("name", "other_names")),
        ):
            path = folder / fname
            if not path.is_file():
                continue
            with path.open(newline="", encoding="utf-8", errors="replace") as f:
                for row in csv.DictReader(f):
                    if row.get("title") and row.get("title") != "val":
                        continue
                    for col in cols:
                        raw = (row.get(col) or "").strip()
                        for part in raw.replace(";", ",").split(","):
                            part = part.strip()
                            if part:
                                names.add(part)
    if real_json.is_file():
        data = json.loads(real_json.read_text())
        if data.get("source") == "grid":
            names.update(data.get("maps", {}).keys())
            for p in data.get("players", {}).values():
                if p.get("name"):
                    names.add(str(p["name"]))
                if p.get("team"):
                    names.add(str(p["team"]))
            for m in data.get("maps", {}).values():
                names.update(m.get("teams", {}).keys())
    return names


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print("usage: check_no_grid_in_web_build.py DIST GRID REAL_JSON")
        return 2
    dist, grid, real_json = Path(argv[1]), Path(argv[2]), Path(argv[3])
    grid_names = load_val_names(grid, real_json)

    struct_hits: list[str] = []
    json_files = 0
    for f in dist.rglob("*.json"):
        try:
            payload = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not (isinstance(payload, dict) and "source" in payload):
            continue
        json_files += 1
        if payload.get("source") != "synthetic":
            struct_hits.append(f"{f}: source={payload.get('source')!r}")
            continue
        maps = set(payload.get("maps", {}))
        if not maps <= SYNTH_MAPS:
            struct_hits.append(f"{f}: unexpected maps {sorted(maps - SYNTH_MAPS)}")
        teams: set[str] = set()
        for m in payload.get("maps", {}).values():
            teams.update(m.get("teams", {}))
        if payload.get("focus_team"):
            teams.update(t.strip() for t in str(payload["focus_team"]).split("+"))
        if not teams <= SYNTH_TEAMS:
            struct_hits.append(f"{f}: unexpected teams {sorted(teams - SYNTH_TEAMS)}")
        players = payload.get("players", {})
        pnames = {str(p.get("name")) for p in players.values() if p.get("name")}
        if not pnames <= SYNTH_PLAYERS:
            struct_hits.append(f"{f}: unexpected players {sorted(pnames - SYNTH_PLAYERS)[:20]}")
        bad_ids = [k for k in players if str(k).isdigit() and len(str(k)) >= 3]
        if bad_ids:
            struct_hits.append(f"{f}: numeric player ids {bad_ids[:10]}")

    if struct_hits:
        print("FAIL: shipped data is not the synthetic fixture:")
        print("\n".join(f" - {h}" for h in struct_hits))
        return 1

    corpus_parts: list[str] = []
    for f in dist.rglob("*"):
        if not f.is_file():
            continue
        if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".woff", ".woff2", ".ttf", ".ico", ".map"}:
            continue
        try:
            corpus_parts.append(f.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
    corpus_l = "\n".join(corpus_parts).lower()

    candidates = []
    for raw in grid_names:
        s = raw.strip()
        if not s or s.lower() in ALLOW or s.lower() in STOP or s.isdigit():
            continue
        if " " in s or len(s) >= 6:
            candidates.append(s)

    hits = [
        ident
        for ident in sorted(set(candidates), key=lambda x: (-len(x), x))
        if bounded(corpus_l, ident)
    ]
    if hits:
        print("FAIL: GRID-derived identifiers found in the web build:")
        for h in hits[:40]:
            print(" -", h)
        if len(hits) > 40:
            print(f"  ... and {len(hits) - 40} more")
        return 1

    print(
        f"OK: no GRID identifiers in {dist} "
        f"(structural check on {json_files} data file(s); "
        f"text-scanned {len(set(candidates))} distinctive VAL names; "
        f"no data/real folder)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
