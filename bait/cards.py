"""Coach cards, fake recipes, self-scout and the density outline (aggregates only).

Every claim is a *cell*: a set of defender exposures (a player pooled across maps, or a team's
anchors on one site) and one trigger family. A cell is only shown when it passes the evidence rule:

* at least MIN_TRAIN exposures in the entity's earlier series and MIN_TEST in its later series
  (forward in time, never splitting a series), and
* the held-out check: a "differs from league" claim (train 95% Wilson CI excludes the league-expected
  rate for the same situations) must point the same way on the held-out series; a "typical" claim
  (CI includes expected) must have its held-out rate inside the train CI.

Everything else is labelled "insufficient evidence".
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np

from .survival import kaplan_meier, wilson
from .triggers import Record, TRIGGER_TYPES, family

FAMILIES = ("util1", "util2+", "kill", "sight")
FAMILY_LABEL = {"util1": "1 utility", "util2+": "2+ utility", "kill": "a kill", "sight": "3+ players seen"}
FAMILY_COST = {"util1": 1, "util2+": 2, "kill": 2, "sight": 3}
# kept for the per-trigger league table
TRIGGER_LABEL = {"util1": "1 utility", "util2": "2 utility", "util3": "3+ utility",
                 "kill": "a kill", "sight": "3+ players seen"}
MIN_TRAIN, MIN_TEST, T = 15, 6, 6.0
INSUFFICIENT = "insufficient evidence"
RULE = {"min_train": MIN_TRAIN, "min_test": MIN_TEST, "t": T, "split": "per entity, earliest 70% of series train, latest 30% held out",
        "text": (f"Shown only if ≥{MIN_TRAIN} exposures in earlier series and ≥{MIN_TEST} in later (held-out) series, "
                 "and the held-out series agree: same direction vs league for 'differs' claims, inside the 95% CI for "
                 "'typical' claims. Everything else: insufficient evidence.")}


def outcome(r: Record, t: float = T) -> int | None:
    if r.event and r.duration <= t:
        return 1
    if r.duration > t:
        return 0
    return None  # censored before t: unknown


def first_per(recs: list[Record], key) -> list[Record]:
    """One exposure per key (e.g. per round and trigger family): the earliest trigger."""
    seen: dict = {}
    for r in sorted(recs, key=lambda r: r.trigger_t):
        seen.setdefault(key(r), r)
    return list(seen.values())


def split_series(recs: list[Record], frac: float = 0.7) -> tuple[list[Record], list[Record]]:
    series = sorted({(r.date, r.series_id) for r in recs})
    if len(series) < 2:
        return list(recs), []
    cut = min(max(1, math.ceil(len(series) * frac)), len(series) - 1)
    test = {s for _, s in series[cut:]}
    return [r for r in recs if r.series_id not in test], [r for r in recs if r.series_id in test]


def _kn(recs: list[Record]) -> tuple[int, int, float]:
    ys = [(outcome(r), r.expected) for r in recs]
    ys = [(y, e) for y, e in ys if y is not None]
    k = sum(y for y, _ in ys)
    ex = [e for _, e in ys if not math.isnan(e)]
    return k, len(ys), (float(np.mean(ex)) if ex else float("nan"))


def cell(train: list[Record], test: list[Record], fam: str, curve: bool = False) -> dict:
    k, n, e = _kn(train)
    hk, hn, he = _kn(test)
    lo, hi = wilson(k, n)
    direction = 0
    if n and not math.isnan(e):
        direction = 1 if lo > e else -1 if hi < e else 0
    ci_ok = bool(hn and lo <= hk / hn <= hi)
    dir_ok = bool(hn and direction and not math.isnan(he) and np.sign(hk / hn - he) == direction)
    if n < MIN_TRAIN or hn < MIN_TEST:
        status, reason = INSUFFICIENT, f"needs ≥{MIN_TRAIN} train / ≥{MIN_TEST} held-out exposures (has {n}/{hn})"
    elif direction:
        status, reason = ("replicated", "") if dir_ok else (INSUFFICIENT, "held-out series went the other way")
    else:
        status, reason = ("typical", "") if ci_ok else (INSUFFICIENT, "held-out rate outside the train 95% CI")
    out = {"family": fam, "label": FAMILY_LABEL[fam], "k": k, "n": n, "rate": round(k / n, 3) if n else None,
           "ci": [round(lo, 3), round(hi, 3)], "expected": None if math.isnan(e) else round(e, 3),
           "direction": direction, "heldout": {"k": hk, "n": hn, "rate": round(hk / hn, 3) if hn else None,
                                               "expected": None if math.isnan(he) else round(he, 3)},
           "ci_ok": ci_ok, "dir_ok": dir_ok, "status": status, "reason": reason,
           "shown": status in ("replicated", "typical")}
    if curve and n >= MIN_TRAIN:
        km = kaplan_meier([r.duration for r in train], [r.event for r in train])
        out["curve"] = [{"t": float(t), "s": round(km.at(t), 4)} for t in range(0, 21)]
    return out


def _sentence(name: str, c: dict, where: str = "") -> str:
    lead = f"{name}{where}"
    rate, exp = c["rate"], c["expected"]
    if c["status"] == "replicated":
        verb = "leaves early" if c["direction"] > 0 else "holds"
        return (f"{lead} {verb}: leaves within {T:.0f}s after {c['label']} elsewhere in {rate:.0%} ({c['k']}/{c['n']}) "
                f"vs {exp:.0%} expected; held out {c['heldout']['k']}/{c['heldout']['n']} vs {c['heldout']['expected']:.0%}.")
    if c["status"] == "typical":
        return f"{lead}: league-typical after {c['label']} ({rate:.0%}, n={c['n']}; held out {c['heldout']['k']}/{c['heldout']['n']})."
    return f"{lead}: {INSUFFICIENT} after {c['label']} ({c['reason']})."


# ------------------------------------------------------------- player cards
def player_cards(recs: list[Record], names: dict[str, str] | None = None) -> dict[str, dict]:
    """One card per player, pooled across maps and anchor sites (one exposure per round and family)."""
    names = names or {}
    by_p = defaultdict(list)
    for r in recs:
        by_p[r.player].append(r)
    cards = {}
    for pid, mine in by_p.items():
        mine = first_per(mine, lambda r: (r.series_id, r.game_id, r.round, family(r.trigger)))
        tr, te = split_series(mine)
        cells = [cell([r for r in tr if family(r.trigger) == f], [r for r in te if family(r.trigger) == f], f, curve=True)
                 for f in FAMILIES]
        latest = max(mine, key=lambda r: r.date)
        name = latest.player_name or pid
        rounds_by_map = Counter((r.map) for r in first_per(mine, lambda r: (r.series_id, r.game_id, r.round)))
        anchor_by_map = defaultdict(Counter)
        for r in first_per(mine, lambda r: (r.series_id, r.game_id, r.round)):
            anchor_by_map[r.map][r.anchor] += 1
        claims = [c for c in cells if c["status"] == "replicated"]
        head = max(claims, key=lambda c: abs(c["rate"] - c["expected"]), default=None)
        cards[pid] = {
            "player": pid, "name": name, "team": names.get(latest.team, latest.team),
            "roles": dict(Counter(r.role for r in mine).most_common()),
            "maps": dict(rounds_by_map.most_common()),
            "anchors": {m: c.most_common(1)[0][0] for m, c in anchor_by_map.items()},
            "n_series": len({r.series_id for r in mine}), "n_heldout_series": len({r.series_id for r in te}),
            "cells": cells,
            "headline": _sentence(name, head) if head else f"{name}: no claim passes the evidence rule yet ({INSUFFICIENT}).",
            "headline_status": head["status"] if head else INSUFFICIENT,
            "evidence": sorted({f"{r.series_id} {r.map} r{r.round}" for r in mine})[:40],
        }
    return cards


# --------------------------------------------------------- team-level cards
def team_site_cards(recs: list[Record]) -> dict[str, dict]:
    """Fallback when player cells are thin: all of a team's anchors on one site of one map."""
    by_site = defaultdict(list)
    for r in recs:
        by_site[r.anchor].append(r)
    out = {}
    for site, rs in sorted(by_site.items()):
        rs = first_per(rs, lambda r: (r.series_id, r.game_id, r.round, r.player, family(r.trigger)))
        tr, te = split_series(rs)
        out[site] = {"cells": [cell([r for r in tr if family(r.trigger) == f], [r for r in te if family(r.trigger) == f], f)
                               for f in FAMILIES],
                     "defenders_per_round": round(len({(r.series_id, r.game_id, r.round, r.player) for r in rs}) /
                                                  max(len({(r.series_id, r.game_id, r.round) for r in rs}), 1), 2)}
    return out


# --------------------------------------------------------------- recipes
def fake_recipes(team_recs: list[Record], league_recs: list[Record], zones, label: str) -> list[dict]:
    """For each real target: which fake site and trigger empties it most per unit of utility.

    Cells are (target anchors, fake site, family). The team's own evidence is used when it passes the
    rule; otherwise the league pattern for that map (all teams) if it passes; otherwise nothing.
    """
    out = []
    names = [z.name for z in zones]
    for target in names:
        mine = [r for r in team_recs if r.anchor == target]
        if not mine:
            continue
        rounds = {(r.series_id, r.game_id, r.round) for r in mine}
        n_def = len({(r.series_id, r.game_id, r.round, r.player) for r in mine}) / max(len(rounds), 1)
        options = []
        for fake in names:
            if fake == target:
                continue
            for f in FAMILIES:
                key = lambda r: (r.series_id, r.game_id, r.round, r.player)
                sel = lambda rs: first_per([r for r in rs if r.anchor == target and r.trigger_zone == fake
                                            and family(r.trigger) == f], key)
                tr, te = split_series(sel(mine))
                c, source = cell(tr, te, f), label
                if not c["shown"]:
                    ltr, lte = split_series(sel(league_recs))
                    lc = cell(ltr, lte, f)
                    if lc["shown"]:
                        c, source = lc, "league pattern (team evidence insufficient)"
                options.append({"fake_at": fake, "family": f, "label": FAMILY_LABEL[f], "cost": FAMILY_COST[f],
                                "source": source, "cell": c,
                                "expected_leavers": round((c["rate"] or 0) * n_def, 2) if c["shown"] else None,
                                "per_cost": round((c["rate"] or 0) * n_def / FAMILY_COST[f], 3) if c["shown"] else None})
        ok = [o for o in options if o["cell"]["shown"]]
        ok.sort(key=lambda o: (-o["per_cost"], -o["expected_leavers"], o["source"] != label))
        best = ok[0] if ok else None
        sentence = (f"Show {best['label']} at {best['fake_at']}: about {best['expected_leavers']:.1f} of {n_def:.1f} {target} "
                    f"anchors leave within {T:.0f}s ({best['cell']['k']}/{best['cell']['n']}, held out "
                    f"{best['cell']['heldout']['k']}/{best['cell']['heldout']['n']}; {best['source']}). Then hit {target}."
                    if best else f"Real hit {target}: {INSUFFICIENT} for any fake.")
        out.append({"target": target, "defenders": round(n_def, 2), "best": best, "options": options, "sentence": sentence})
    return out


# ------------------------------------------------------------- self-scout
def fakeability(cards: list[dict]) -> list[dict]:
    """Lift over league-expected after cheap utility (1 or 2+), only from cells that pass the rule."""
    rows = []
    for c in cards:
        cheap = [x for x in c["cells"] if x["family"] in ("util1", "util2+")]
        ok = [x for x in cheap if x["shown"]]
        lift = float(np.mean([x["rate"] - x["expected"] for x in ok])) if ok else None
        rows.append({"player": c["player"], "name": c["name"], "fakeability": None if lift is None else round(lift, 3),
                     "status": "ok" if ok else INSUFFICIENT, "n": int(sum(x["n"] for x in cheap))})
    return sorted(rows, key=lambda r: (r["fakeability"] is None, -(r["fakeability"] or 0)))


def replication_summary(cells: list[dict]) -> dict:
    """Honest scoreboard for a list of cells."""
    old = [c for c in cells if c["n"] >= 8 and c["heldout"]["n"] >= 3]
    elig = [c for c in cells if c["n"] >= MIN_TRAIN and c["heldout"]["n"] >= MIN_TEST]
    diff = [c for c in elig if c["direction"]]
    typ = [c for c in elig if not c["direction"]]
    pct = lambda a, b: round(a / b, 3) if b else None
    return {"cells": len(cells),
            "old_rule": {"checkable": len(old), "ci_replicated": pct(sum(c["ci_ok"] for c in old), len(old))},
            "eligible": len(elig), "ci_replicated_eligible": pct(sum(c["ci_ok"] for c in elig), len(elig)),
            "differs_claims": len(diff), "differs_replicated": pct(sum(c["dir_ok"] for c in diff), len(diff)),
            "typical_claims": len(typ), "typical_replicated": pct(sum(c["ci_ok"] for c in typ), len(typ)),
            "shown": sum(c["shown"] for c in cells),
            "shown_differs": sum(c["status"] == "replicated" for c in cells)}


def league_rates(recs: list[Record], t: float = T) -> dict[str, float]:
    out = {}
    for trig in TRIGGER_TYPES:
        ys = [outcome(r, t) for r in recs if r.trigger == trig]
        ys = [y for y in ys if y is not None]
        if ys:
            out[trig] = round(sum(ys) / len(ys), 3)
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
