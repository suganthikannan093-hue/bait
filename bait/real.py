"""Run Bait on local GRID VALORANT data: parallel streaming read, local cache (git-ignored)."""
from __future__ import annotations

import csv
import pickle
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .grid_reader import data_dir, merge_supplement, read_series

KNOWN_SITES = {"haven": 3, "lotus": 3}


def series_index(root: Path) -> list[dict]:
    with open(root / "val" / "series.csv", newline="") as fh:
        rows = list(csv.DictReader(fh))
    invalid = set()
    games = root / "meta" / "games.csv"
    if games.exists():
        with open(games, newline="") as fh:
            for g in csv.DictReader(fh):
                if g["title"] == "val" and g.get("session_valid") == "False":
                    invalid.add(g["series_id"])
    for r in rows:
        r["invalid"] = r["series_id"] in invalid
        r["low_rate"] = r["event"].startswith("VCT Americas") and "2025" in r["event"]
    return rows


def team_names(root: Path) -> dict[str, str]:
    with open(root / "meta" / "teams.csv", newline="") as fh:
        return {r["team_id"]: r["name"] for r in csv.DictReader(fh) if r["title"] == "val"}


def _load_one(args):
    path, meta, cache = args
    cf = cache / f"{meta['series_id']}.pkl"
    if cf.exists():
        return pickle.loads(cf.read_bytes())
    try:
        rounds = read_series(path, {"date": meta["scheduled_start"][:10]})
    except Exception as e:  # keep going; report later
        return {"error": f"{meta['series_id']}: {e!r}"}
    for r in rounds:
        r.low_rate = meta["low_rate"]
    if meta.get("ability_supplement"):
        merge_supplement(rounds, path.parent.parent / meta["ability_supplement"])
    cf.write_bytes(pickle.dumps(rounds))
    return rounds


def load_rounds(limit: int = 0, events: list[str] | None = None, workers: int = 6,
                cache: Path = Path("out/real/cache_v2"), include_low_rate: bool = True):
    root = data_dir()
    cache.mkdir(parents=True, exist_ok=True)
    idx = [r for r in series_index(root) if not r["invalid"]]
    if not include_low_rate:
        idx = [r for r in idx if not r["low_rate"]]
    if events:
        idx = [r for r in idx if any(e.lower() in r["event"].lower() for e in events)]
    if limit:
        idx = idx[:limit]
    jobs = [(root / r["file"], r, cache) for r in idx]
    rounds, errors = [], []
    with ProcessPoolExecutor(workers) as ex:
        for res in ex.map(_load_one, jobs, chunksize=2):
            if isinstance(res, dict):
                errors.append(res["error"])
            else:
                rounds.extend(res)
    return rounds, errors, len(idx)
