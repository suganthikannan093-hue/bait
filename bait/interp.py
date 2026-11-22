"""Positions between events: linear interpolation with a gap cap (never invent long gaps)."""
from __future__ import annotations

import bisect
from dataclasses import dataclass

from .model import Sample


STATIONARY_CM = 300.0


def position_at(track: list[Sample], t: float, max_gap_s: float = 3.0) -> tuple[float, float] | None:
    """Interpolated (x, y) at time t, or None if t falls in a gap longer than max_gap_s.

    Exception: a long gap whose two bracketing samples are within STATIONARY_CM of each
    other is a player holding a spot (GRID only emits positions on events), so we keep it.
    """
    if not track:
        return None
    ts = [s.t for s in track]
    i = bisect.bisect_left(ts, t)
    if i < len(ts) and ts[i] == t:
        return track[i].x, track[i].y
    if i == 0 or i == len(ts):
        return None
    a, b = track[i - 1], track[i]
    if b.t - a.t > max_gap_s and ((b.x - a.x) ** 2 + (b.y - a.y) ** 2) ** 0.5 > STATIONARY_CM:
        return None
    w = (t - a.t) / (b.t - a.t)
    return a.x + w * (b.x - a.x), a.y + w * (b.y - a.y)


@dataclass
class Crossing:
    """When a predicate on position first became true, bracketed by real samples."""
    t_est: float      # interpolated crossing time
    t_lo: float       # last real sample where predicate was false
    t_hi: float       # first real sample where predicate was true
    exact: bool       # bracket <= max_gap_s (point estimate), else interval-censored


def first_crossing(track: list[Sample], t0: float, t1: float, pred, max_gap_s: float = 3.0,
                   steps: int = 8) -> Crossing | None:
    """First time in (t0, t1] that pred(x, y) becomes true, confirmed by a real sample."""
    prev = None
    for s in track:
        if s.t < t0:
            prev = s
            continue
        if s.t > t1:
            break
        if pred(s.x, s.y):
            if prev is None:
                return Crossing(s.t, s.t, s.t, True)
            if pred(prev.x, prev.y):
                return Crossing(prev.t, prev.t, prev.t, True)
            gap = s.t - prev.t
            t_est = s.t
            for k in range(1, steps + 1):  # sub-step along the segment to place the crossing
                w = k / steps
                if pred(prev.x + w * (s.x - prev.x), prev.y + w * (s.y - prev.y)):
                    t_est = prev.t + w * gap
                    break
            return Crossing(max(t_est, t0), max(prev.t, t0), s.t, gap <= max_gap_s)
        prev = s
    return None
