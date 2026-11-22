"""Coach cards, fake recipes, self-scout, and the density map outline (aggregates only)."""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np

from .survival import HazardModel, kaplan_meier, wilson
from .triggers import Record, TRIGGER_TYPES
from .zones import Zone

TRIGGER_LABEL = {"util1": "1 utility", "util2": "2+ utility", "util3": "3+ utility",
                 "kill": "a kill", "sight": "3+ players seen"}
TRIGGER_COST = {"util1": 1, "util2": 2, "util3": 3, "kill": 2, "sight": 3}
MIN_N = 8


def _rate_by(recs: list[Record], t: float) -> tuple[int, int]:
    k = sum(1 for r in recs if r.event and r.duration <= t)
    n = sum(1 for r in recs if (r.event and r.duration <= t) or r.duration > t)
    return k, n


def _curve(recs: list[Record], horizon: float = 20.0, step: float = 1.0) -> list[dict]:
    km = kaplan_meier([r.duration for r in recs], [r.event for r in recs])
    return [{"t": float(t), "s": round(km.at(t), 4)} for t in np.arange(0, horizon + step, step)]


def player_cards(train: list[Record], test: list[Record], team: str, map_name: str, t: float = 6.0) -> list[dict]:
    cards = []
    tr_team = [r for r in train if r.team == team and r.map == map_name]
    te_team = [r for r in test if r.team == team and r.map == map_name]
    for pid in sorted({r.player for r in tr_team}):
        mine = [r for r in tr_team if r.player == pid]
        anchors = Counter((r.round, r.series_id, r.anchor) for r in mine)
        anchor_count = Counter(a for (_, _, a) in anchors)
        anchor, a_n = anchor_count.most_common(1)[0]
        per_trig = []
        for trig in TRIGGER_TYPES:
            sub = [r for r in mine if r.trigger == trig]
            k, n = _rate_by(sub, t)
            if n == 0:
                continue
            lo, hi = wilson(k, n)
            hk, hn = _rate_by([r for r in te_team if r.player == pid and r.trigger == trig], t)
            held = None if hn < 3 else bool(lo <= hk / hn <= hi)
            per_trig.append({"trigger": trig, "label": TRIGGER_LABEL[trig], "k": k, "n": n,
                             "rate": round(k / n, 3), "ci": [round(lo, 3), round(hi, 3)],
                             "heldout": {"k": hk, "n": hn, "replicated": held},
                             "enough": n >= MIN_N, "curve": _curve(sub)})
        ok = [p for p in per_trig if p["enough"]]
        best = max(ok, key=lambda p: (p["rate"], -TRIGGER_COST[p["trigger"]]), default=None)
        stubborn = min(ok, key=lambda p: p["rate"], default=None)
        name = mine[0].player_name
        headline = (f"{name} leaves {anchor} within {t:.0f}s after {best['label']} elsewhere in "
                    f"{best['rate']:.0%} of rounds ({best['k']}/{best['n']})") if best else f"{name}: not enough rounds yet"
        cards.append({"player": pid, "name": name, "role": mine[0].role, "anchor": anchor,
                      "anchor_share": round(a_n / max(sum(anchor_count.values()), 1), 3),
                      "headline": headline, "best": best and best["trigger"],
                      "discipline": stubborn and {"trigger": stubborn["trigger"], "label": stubborn["label"],
                                                  "stay_rate": round(1 - stubborn["rate"], 3), "n": stubborn["n"]},
                      "triggers": per_trig,
                      "evidence": sorted({f"{r.series_id} r{r.round}" for r in mine})[:40]})
    return cards


def fake_recipes(cards: list[dict], zones: list[Zone], t: float = 6.0) -> list[dict]:
    """For each real target site: which trigger elsewhere empties it fastest per unit of utility."""
    out = []
    for target in (z.name for z in zones):
        anchored = [c for c in cards if c["anchor"] == target]
        if not anchored:
            continue
        options = []
        for trig in TRIGGER_TYPES:
            exp, ev, ok = 0.0, [], True
            for c in anchored:
                tr = next((p for p in c["triggers"] if p["trigger"] == trig and p["enough"]), None)
                if tr is None:
                    ok = False
                    break
                exp += tr["rate"]
                ev.append({"name": c["name"], "rate": tr["rate"], "n": tr["n"],
                           "replicated": tr["heldout"]["replicated"]})
            if ok:
                options.append({"trigger": trig, "label": TRIGGER_LABEL[trig], "cost": TRIGGER_COST[trig],
                                "expected_leavers": round(exp, 2), "per_cost": round(exp / TRIGGER_COST[trig], 3),
                                "evidence": ev})
        if not options:
            continue
        options.sort(key=lambda o: (-o["per_cost"], -o["expected_leavers"]))
        best = options[0]
        fake_site = next((z.name for z in zones if z.name != target), "?")
        out.append({"target": target, "fake_at": fake_site, "defenders": len(anchored), "best": best,
                    "options": options,
                    "sentence": (f"Show {best['label']} at {fake_site}: on average {best['expected_leavers']:.1f} of "
                                 f"{len(anchored)} {target} defenders leave within {t:.0f}s. Then hit {target}.")})
    return out


def fakeability(cards: list[dict], league: dict[str, float]) -> list[dict]:
    """Self-scout: lift of cheap triggers over the league rate for the same trigger."""
    rows = []
    for c in cards:
        cheap = [p for p in c["triggers"] if p["trigger"] in ("util1", "util2") and p["enough"]]
        if not cheap:
            continue
        lift = float(np.mean([p["rate"] - league.get(p["trigger"], 0.0) for p in cheap]))
        rows.append({"player": c["player"], "name": c["name"], "anchor": c["anchor"],
                     "fakeability": round(lift, 3), "n": int(sum(p["n"] for p in cheap))})
    return sorted(rows, key=lambda r: -r["fakeability"])


def league_rates(recs: list[Record], t: float = 6.0) -> dict[str, float]:
    out = {}
    for trig in TRIGGER_TYPES:
        k, n = _rate_by([r for r in recs if r.trigger == trig], t)
        if n:
            out[trig] = round(k / n, 3)
    return out


def density(points: list[tuple[float, float]], bins: int = 48) -> dict:
    """Coarse occupancy grid (aggregate) used to draw an original map outline."""
    a = np.array(points, float)
    xmin, ymin = a.min(0) - 500
    xmax, ymax = a.max(0) + 500
    H, _, _ = np.histogram2d(a[:, 0], a[:, 1], bins=bins, range=[[xmin, xmax], [ymin, ymax]])
    H = np.log1p(H)
    H = (H / H.max() * 100).round().astype(int) if H.max() > 0 else H.astype(int)
    return {"bins": bins, "bounds": [float(xmin), float(ymin), float(xmax), float(ymax)], "cells": H.tolist()}
