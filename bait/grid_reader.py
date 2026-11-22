"""Stream a GRID VALORANT series feed (.jsonl.zst) into canonical Round objects.

Follows the documented GRID format (envelopes of events; full states at
structural moments; partial states otherwise; `!` actions roll back earlier
events). Never writes raw or extracted data into the repository.

NOTE: written against the published format; it will be validated on the real
feeds once hackathon registration and data access are approved.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .model import Cast, Kill, Plant, Player, Round, Sample  # noqa: F401


def data_dir() -> Path:
    return Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))


def _ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def _open(path: Path):
    import zstandard  # lazy: only needed for real data
    return zstandard.open(path, "rt", encoding="utf-8")


def envelopes(path: Path) -> Iterator[dict]:
    with _open(path) as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def _game(state: dict, game_id: str | None) -> dict | None:
    games = state.get("games") or []
    if game_id:
        for g in games:
            if g.get("id") == game_id:
                return g
    return games[-1] if games else None


def read_series(path: Path, series_meta: dict | None = None) -> list[Round]:
    series_meta = series_meta or {}
    rounds: list[Round] = []
    rolled_back: set[str] = set()
    cur: Round | None = None
    t0: float | None = None
    game_id = map_name = None
    players: dict[str, Player] = {}
    side_of_team: dict[str, str] = {}
    round_no = 0

    def snapshot(g: dict, t: float):
        for team in g.get("teams", []) or []:
            for p in team.get("players", []) or []:
                pos = p.get("position")
                pid = p.get("id")
                if pos and pid and cur is not None and p.get("alive", True) is not False:
                    cur.tracks.setdefault(pid, []).append(Sample(t, float(pos["x"]), float(pos["y"])))

    for env in envelopes(path):
        when = _ts(env["occurredAt"])
        for ev in env.get("events", []):
            typ = ev.get("type", "")
            state = ev.get("seriesState") or {}
            if typ == "series-!started-game":
                gid = (ev.get("target") or {}).get("id")
                if gid:
                    rolled_back.add(gid)
                continue
            if typ == "series-started-game":
                tgt_id = (ev.get("target") or {}).get("id")
                g = _game(state, tgt_id)
            else:
                g = _game(state, game_id)
            if typ == "series-started-game" and g:
                game_id = g.get("id")
                map_name = (g.get("map") or {}).get("name", "unknown")
                round_no = 0
            if g and ev.get("includesFullState"):
                for team in g.get("teams", []) or []:
                    side_of_team[team.get("id")] = team.get("side", "")
                    for p in team.get("players", []) or []:
                        players[p["id"]] = Player(p["id"], p.get("name", p["id"]), team.get("id"),
                                                  agent=(p.get("character") or {}).get("name", ""))
            if typ == "round-ended-freezetime" and game_id:
                round_no += 1
                att = next((t for t, s in side_of_team.items() if s == "attacker"), "")
                dfn = next((t for t, s in side_of_team.items() if s == "defender"), "")
                t0 = when
                cur = Round(str(env.get("seriesId")), game_id, map_name or "unknown", round_no, att, dfn, 0.0,
                            {k: v for k, v in players.items() if v.team in (att, dfn)},
                            date=series_meta.get("date", env["occurredAt"][:10]), t0_abs=when)
            if cur is None or t0 is None:
                continue
            t = when - t0
            if g:
                snapshot(g, t)
            actor, target = ev.get("actor") or {}, ev.get("target") or {}
            if typ == "player-used-ability":
                pos = _player_pos(g, actor.get("id"))
                if pos:
                    cur.casts.append(Cast(t, actor.get("id"), *pos, ability=(target or {}).get("id", "")))
            elif typ == "player-killed-player":
                pos = _player_pos(g, target.get("id"))
                if pos:
                    cur.kills.append(Kill(t, actor.get("id"), target.get("id"), *pos))
            elif typ == "player-completed-plantBomb":
                pos = _player_pos(g, actor.get("id"))
                if pos:
                    cur.plant = Plant(t, actor.get("id"), *pos)
            elif typ in ("game-ended-round", "team-won-round"):
                cur.end_t = t
                if typ == "team-won-round":
                    cur.winner = actor.get("id", "")
                if typ == "game-ended-round":
                    rounds.append(cur)
                    cur, t0 = None, None
    return [r for r in rounds if r.game_id not in rolled_back]


def _player_pos(g: dict | None, pid: str | None):
    if not g or not pid:
        return None
    for team in g.get("teams", []) or []:
        for p in team.get("players", []) or []:
            if p.get("id") == pid and p.get("position"):
                return float(p["position"]["x"]), float(p["position"]["y"])
    return None


def merge_supplement(rounds: list[Round], path: Path, max_offset_ms: float = 1200.0) -> int:
    """Add the ability supplement's movement frames (about 5 Hz around each cast) to the caster's track.

    Frames are placed at occurred_at + offset_ms on the round clock. Returns samples added.
    """
    if not path.exists():
        return 0
    by_game: dict[str, list[Round]] = {}
    for r in rounds:
        by_game.setdefault(r.game_id, []).append(r)
    added = 0
    with _open(path) as fh:
        for line in fh:
            if not line.strip():
                continue
            c = json.loads(line)
            rs = by_game.get(c.get("game_id"))
            if not rs:
                continue
            t_cast = _ts(c["occurred_at"])
            r = next((x for x in rs if x.t0_abs <= t_cast <= x.t0_abs + x.end_t), None)
            if r is None:
                continue
            pid = c.get("player_id")
            for key in ("frame_before", "frame_after"):
                f = c.get(key)
                if not f or abs(f.get("offset_ms", 1e9)) > max_offset_ms or not f.get("position"):
                    continue
                t = t_cast + f["offset_ms"] / 1000.0 - r.t0_abs
                if 0 <= t <= r.end_t:
                    r.tracks.setdefault(pid, []).append(Sample(t, float(f["position"]["x"]), float(f["position"]["y"])))
                    r.n_supp += 1
                    added += 1
    for r in rounds:
        if r.n_supp:
            for pid, tr in r.tracks.items():
                tr.sort(key=lambda s: s.t)
    return added
