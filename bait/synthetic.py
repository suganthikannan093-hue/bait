"""Synthetic VALORANT-like rounds, so the whole pipeline runs without GRID data.

Fictional map, teams and players. Each defender has a latent rotation propensity
per trigger type; the generator emits event-driven position snapshots (dense in
fights, sparse in quiet periods), like the GRID feed. Ground-truth propensities
are returned so tests can check the model recovers them.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np

from .model import Cast, Kill, Plant, Player, Round, Sample

SITES = {"A": (-3500.0, 1500.0), "B": (3500.0, 1500.0)}
MID = (0.0, 500.0)
ATT_SPAWN = (0.0, -6000.0)
DEF_SPAWN = (0.0, 5000.0)
SPEED = 600.0  # cm/s
TRIGGER_MULT = {0: 0.15, 1: 0.6, 2: 1.0, 3: 1.4}
KILL_BONUS = 0.5
ROLES = ["sentinel", "controller", "initiator", "duelist", "initiator"]
PATCHES = ("9.10", "9.11")  # fictional labels, assigned consistently per series


def _team_names(n: int) -> list[str]:
    base = ["Cloud9", "Northwind", "Ember Six", "Halcyon", "Vanta", "Kestrel", "Polaris", "Driftwood",
            "Saltmarsh", "Ironbark"]
    return base[:n]


def _mover(start, target, t0, speed=SPEED):
    dx, dy = target[0] - start[0], target[1] - start[1]
    dist = math.hypot(dx, dy)
    dur = dist / speed

    def pos(t):
        if t <= t0:
            return start
        w = min((t - t0) / dur, 1.0) if dur > 0 else 1.0
        return start[0] + w * dx, start[1] + w * dy
    return pos


def make_league(n_teams: int = 8, n_series: int = 120, maps_per_series: int = 2, rounds_per_map: int = 22,
                seed: int = 7):
    rng = np.random.default_rng(seed)
    teams = _team_names(n_teams)
    players: dict[str, Player] = {}
    propensity: dict[str, float] = {}
    for ti, t in enumerate(teams):
        team_speed = rng.lognormal(0, 0.35)
        for k in range(5):
            pid = f"{t[:3].lower()}{k}"
            players[pid] = Player(pid, f"{t.split()[0]}_{['Ace','Bolt','Cove','Dusk','Echo'][k]}", t,
                                  agent="", role=ROLES[k])
            propensity[pid] = float(team_speed * rng.lognormal(0, 0.45) * 0.22)  # base hazard /s
    rounds: list[Round] = []
    d0 = date(2025, 1, 15)
    for s in range(n_series):
        a, b = rng.choice(len(teams), 2, replace=False)
        sid = f"syn{s:04d}"
        day = d0 + timedelta(days=int(s * 600 / n_series))
        for g in range(maps_per_series):
            gid = f"{sid}-g{g}"
            for rn in range(rounds_per_map):
                att, dfn = (teams[a], teams[b]) if (rn < rounds_per_map // 2) ^ (g % 2 == 1) else (teams[b], teams[a])
                r = _round(rng, sid, gid, rn + 1, att, dfn, players, propensity, day.isoformat())
                r.patch = PATCHES[s % len(PATCHES)]
                rounds.append(r)
    return rounds, players, propensity


def _round(rng, sid, gid, number, att, dfn, players, propensity, day) -> Round:
    roster = {p: pl for p, pl in players.items() if pl.team in (att, dfn)}
    dps = [p for p, pl in roster.items() if pl.team == dfn]
    aps = [p for p, pl in roster.items() if pl.team == att]
    # defender setup: 2 on A, 2 on B, 1 mid roamer
    posts = ["A", "A", "B", "B", "MID"]
    order = [0, 1, 2, 3, 4]  # stable roles per team (player k holds posts[k]) ...
    if rng.random() < 0.15:  # ... with occasional swaps between the two sites
        i, j = int(rng.integers(0, 2)), int(rng.integers(2, 4))
        order[i], order[j] = order[j], order[i]
    post_of = {dps[i]: posts[order[i]] for i in range(5)}
    def post_xy(p):
        if post_of[p] == "MID":
            return MID
        cx, cy = SITES[post_of[p]]
        return cx + rng.normal(0, 250), cy + rng.normal(0, 250)
    def_move = {p: _mover(DEF_SPAWN, post_xy(p), 0.0) for p in dps}
    fake_site = str(rng.choice(["A", "B"]))
    real_site = fake_site if rng.random() < 0.4 else ("B" if fake_site == "A" else "A")
    k_util = int(rng.choice([0, 1, 2, 3], p=[0.15, 0.3, 0.35, 0.2]))
    tf = float(rng.uniform(22, 50))
    fx, fy = SITES[fake_site]
    casts: list[Cast] = []
    caster = list(aps)
    for j in range(k_util):
        casts.append(Cast(tf + 0.6 * j, caster[j], fx + rng.normal(0, 350), fy - 900 + rng.normal(0, 300), "util"))
    kill_at_fake = rng.random() < 0.25
    kills: list[Kill] = []
    t_hit = tf + float(rng.uniform(6, 16))
    # attackers: 3 go to the fake site briefly, then everyone goes to the real site
    att_move = {}
    for i, p in enumerate(aps):
        lurk = (fx + rng.normal(0, 300), fy - 1000 + rng.normal(0, 300)) if i < 3 else (MID[0], MID[1] - 1500)
        m1 = _mover(ATT_SPAWN, lurk, 5.0)
        rx, ry = SITES[real_site]
        m2 = _mover(lurk, (rx + rng.normal(0, 300), ry + rng.normal(0, 300)), t_hit)
        att_move[p] = (lambda m1, m2: (lambda t: m1(t) if t < t_hit else m2(t)))(m1, m2)
    # defender rotations for those not anchored at the trigger site
    rot_start: dict[str, float] = {}
    for p in dps:
        if post_of[p] in (fake_site, "MID"):
            continue
        lam = propensity[p] * (TRIGGER_MULT[k_util] + (KILL_BONUS if kill_at_fake else 0.0))
        delay = float(rng.exponential(1 / lam)) + 0.5
        rot_start[p] = tf + delay
    def_final = {}
    for p in dps:
        base = def_move[p]
        if p in rot_start:
            t0 = rot_start[p]
            start = base(t0)
            m = _mover(start, (fx + rng.normal(0, 300), fy + rng.normal(0, 300)), t0)
            def_final[p] = (lambda base, m, t0: (lambda t: base(t) if t < t0 else m(t)))(base, m, t0)
        else:
            def_final[p] = base
    if kill_at_fake:
        victims = [p for p in dps if post_of[p] == fake_site]
        if victims:
            v = victims[0]
            vx, vy = def_final[v](tf + 0.3)
            kills.append(Kill(tf + 0.3, aps[0], v, vx, vy))
    plant = None
    end_t = t_hit + 22
    if rng.random() < 0.7:
        rx, ry = SITES[real_site]
        pt = t_hit + float(rng.uniform(4, 9))
        plant = Plant(pt, aps[1], rx + rng.normal(0, 350), ry + rng.normal(0, 350))
        end_t = pt + float(rng.uniform(8, 40))
        for p in dps:
            dead = any(k.victim == p for k in kills)
            if not dead and post_of[p] == real_site and p not in rot_start and rng.random() < 0.5:
                t = pt - float(rng.uniform(0, 3))
                x, y = def_final[p](t)
                kills.append(Kill(t, aps[2], p, x, y))
    # event-driven snapshot times: sparse (~0.7/s) in quiet play, dense (4/s) near action
    times = set([0.0])
    t = 0.0
    while t < end_t:
        busy = any(abs(t - c) < 10 for c in (tf, t_hit))
        t += float(rng.exponential(0.25 if busy else 1.4))
        times.add(round(min(t, end_t), 3))
    times.update(c.t for c in casts)
    death = {k.victim: k.t for k in kills}
    tracks = {}
    for p in dps + aps:
        mv = def_final[p] if p in def_final else att_move[p]
        tracks[p] = [Sample(tt, *mv(tt)) for tt in sorted(times) if tt <= death.get(p, 1e9)]
    return Round(sid, gid, "Synthwave", number, att, dfn, end_t, roster, tracks, casts,
                 sorted(kills, key=lambda k: k.t), plant, winner="", date=day)
