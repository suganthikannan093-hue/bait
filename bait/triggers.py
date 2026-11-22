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


def find_triggers(r: Round, zones: list[Zone], window_s: float = 4.0, near_m: float = 800.0,
                  max_gap_s: float = 3.0) -> list[Trigger]:
    """First trigger of each type per zone in the round."""
    att = set(r.attackers())
    found: dict[tuple[str, str], Trigger] = {}

    def add(kind: str, t: float, z: str):
        key = (kind, z)
        if key not in found or t < found[key].t:
            found[key] = Trigger(kind, t, z)

    casts = sorted((c for c in r.casts if c.player in att), key=lambda c: c.t)
    for z in zones:
        zc = [c for c in casts if z.dist(c.x, c.y) <= z.radius + near_m]
        for i, c in enumerate(zc):
            n = sum(1 for d in zc[: i + 1] if c.t - d.t <= window_s)
            for k in (1, 2, 3):
                if n >= k:
                    add(f"util{k}", c.t, z.name)
        for k in r.kills:
            if k.killer in att and z.contains(k.x, k.y):
                add("kill", k.t, z.name)
                break
        # sight: >=3 attackers inside the zone at a sampled moment
        times = sorted({s.t for p in att for s in r.tracks.get(p, [])})
        for t in times:
            inside = 0
            for p in att:
                pos = position_at(r.tracks.get(p, []), t, max_gap_s)
                if pos and z.contains(*pos):
                    inside += 1
            if inside >= 3:
                add("sight", t, z.name)
                break
    return sorted(found.values(), key=lambda t: t.t)


def rotation_records(r: Round, zones: list[Zone], move_cm: float = 1500.0, max_gap_s: float = 3.0,
                     horizon_s: float = 30.0, ref_t: float = 15.0) -> list[Record]:
    zmap = {z.name: z for z in zones}
    anch = anchors(r, zones)
    recs: list[Record] = []
    trigs = find_triggers(r, zones, max_gap_s=max_gap_s)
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
