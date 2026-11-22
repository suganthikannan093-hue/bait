"""Info triggers and time-to-rotate records (with right- and interval-censoring)."""
from __future__ import annotations

from dataclasses import dataclass, asdict

from .interp import first_crossing, position_at
from .model import Round
from .zones import Zone, hold_zone, zone_of

TRIGGER_TYPES = ("util1", "util2", "util3", "kill", "sight")


@dataclass
class Trigger:
    type: str
    t: float
    zone: str


@dataclass
class Record:
    """One defender's exposure to one trigger."""
    series_id: str
    game_id: str
    map: str
    round: int
    date: str
    team: str
    player: str
    player_name: str
    role: str
    anchor: str
    trigger: str
    trigger_zone: str
    trigger_t: float
    duration: float          # observed time to rotate, or time until censoring
    event: bool              # True = rotated
    t_lo: float              # interval for interval-censored events (relative to trigger)
    t_hi: float
    interval: bool
    censor_reason: str       # "", "round_end", "death", "plant_at_anchor"
    dist0: float = 0.0       # defender's distance (cm) to the trigger site at trigger time
    order: int = 0           # 0 = first trigger of the round, 1 = second, ...
    alive_def: int = 5       # defenders alive at trigger time
    alive_att: int = 5
    expected: float = float("nan")  # league-norm P(leave <= 6 s) for this exact situation

    def as_dict(self) -> dict:
        return asdict(self)


def anchors(r: Round, zones: list[Zone], ref_t: float = 15.0, dwell_s: float = 5.0,
            max_gap_s: float = 8.0) -> dict[str, str]:
    """Defender -> site zone they hold at ref_t (must be there for the dwell window)."""
    out = {}
    for p in r.defenders():
        tr = r.tracks.get(p, [])
        names = []
        for t in (ref_t - dwell_s, ref_t - dwell_s / 2, ref_t):
            pos = position_at(tr, t, max_gap_s)
            z = hold_zone(zones, *pos) if pos else None
            names.append(z.name if z else None)
        if names[-1] and names.count(names[-1]) >= 2:
            out[p] = names[-1]
    return out


def family(trigger: str) -> str:
    """Card-level trigger families: 1 utility, 2+ utility, kill, players seen."""
    return {"util1": "util1", "util2": "util2+", "util3": "util2+"}.get(trigger, trigger)


def find_triggers(r: Round, zones: list[Zone], window_s: float = 4.0, near_m: float = 800.0,
                  max_gap_s: float = 3.0, refractory_s: float = 8.0, all_triggers: bool = True) -> list[Trigger]:
    """Info triggers per site zone.

    all_triggers=True counts every episode in the round: a utility *burst* (casts within window_s
    of each other) is one trigger whose type is its size (1, 2, 3+), placed at the burst's first
    cast; kills and "3+ attackers seen" are separate episodes. A new episode of the same type at
    the same site must start refractory_s after the previous one. all_triggers=False keeps only
    the first of each type per site (the v1 behaviour).
    """
    att = set(r.attackers())
    out: list[Trigger] = []
    casts = sorted((c for c in r.casts if c.player in att), key=lambda c: c.t)
    for z in zones:
        last: dict[str, float] = {}

        def add(kind: str, t: float):
            if not all_triggers and kind in last:
                return
            if kind in last and t - last[kind] < refractory_s:
                return
            last[kind] = t
            out.append(Trigger(kind, t, z.name))

        zc = [c for c in casts if z.dist(c.x, c.y) <= z.radius + near_m]
        i = 0
        while i < len(zc):  # utility bursts
            j = i
            while j + 1 < len(zc) and zc[j + 1].t - zc[j].t <= window_s:
                j += 1
            size = min(j - i + 1, 3)
            if all_triggers:
                add(f"util{size}", zc[i].t)
            else:
                for k in range(1, size + 1):
                    add(f"util{k}", zc[i + k - 1].t)
            i = j + 1
        for k in sorted(r.kills, key=lambda k: k.t):
            if k.killer in att and z.contains(k.x, k.y):
                add("kill", k.t)
        times = sorted({s.t for p in att for s in r.tracks.get(p, [])})
        was = False
        for t in times:
            inside = 0
            for p in att:
                pos = position_at(r.tracks.get(p, []), t, max_gap_s)
                if pos and z.contains(*pos):
                    inside += 1
            now = inside >= 3
            if now and not was:
                add("sight", t)
            was = now
    return sorted(out, key=lambda t: t.t)


def rotation_records(r: Round, zones: list[Zone], move_cm: float = 1500.0, max_gap_s: float = 3.0,
                     horizon_s: float = 30.0, ref_t: float = 15.0, all_triggers: bool = True) -> list[Record]:
    zmap = {z.name: z for z in zones}
    anch = anchors(r, zones)
    recs: list[Record] = []
    trigs = find_triggers(r, zones, max_gap_s=max_gap_s, all_triggers=all_triggers)
    for order, trig in enumerate(trigs):
        if trig.t < ref_t:
            continue  # anchors are only established at ref_t
        tz = zmap[trig.zone]
        for p, a in anch.items():
            if a == trig.zone:
                continue  # the trigger is at their own site: not a fake for them
            death = r.death_time(p)
            if death is not None and death <= trig.t:
                continue
            pos0 = position_at(r.tracks.get(p, []), trig.t, max_gap_s)
            if pos0 is None:
                continue
            d0 = tz.dist(*pos0)
            az = zmap[a]
            if not az.holds(*pos0):
                continue  # already off their site when the trigger happened

            def rotated(x, y, d0=d0, tz=tz, az=az):
                return tz.holds(x, y) or (not az.holds(x, y) and d0 - tz.dist(x, y) >= move_cm)

            ends = [(r.end_t, "round_end"), (trig.t + horizon_s, "round_end")]
            if death is not None:
                ends.append((death, "death"))
            if r.plant is not None and r.plant.t > trig.t and az.holds(r.plant.x, r.plant.y):
                ends.append((r.plant.t, "plant_at_anchor"))
            t_end, reason = min(ends)
            cr = first_crossing(r.tracks.get(p, []), trig.t, t_end, rotated, max_gap_s)
            pl = r.players[p]
            dead = {k.victim for k in r.kills if k.t <= trig.t}
            base = dict(dist0=d0, order=order,
                        alive_def=sum(1 for q in r.defenders() if q not in dead),
                        alive_att=sum(1 for q in r.attackers() if q not in dead),
                        series_id=r.series_id, game_id=r.game_id, map=r.map, round=r.number, date=r.date,
                        team=pl.team, player=p, player_name=pl.name, role=pl.role, anchor=a,
                        trigger=trig.type, trigger_zone=trig.zone, trigger_t=trig.t)
            if cr is not None:
                recs.append(Record(**base, duration=cr.t_est - trig.t, event=True,
                                   t_lo=cr.t_lo - trig.t, t_hi=cr.t_hi - trig.t,
                                   interval=not cr.exact, censor_reason=""))
            else:
                dur = max(t_end - trig.t, 0.0)
                recs.append(Record(**base, duration=dur, event=False, t_lo=dur, t_hi=dur,
                                   interval=False, censor_reason=reason))
    return recs
