"""Held-out validation: split by series, forward in time."""
from __future__ import annotations

import numpy as np

from .survival import HazardModel, kaplan_meier
from .triggers import Record


def split_forward(recs: list[Record], test_frac: float = 0.25) -> tuple[list[Record], list[Record]]:
    """Latest series (by date) go to test; never split a series across sets."""
    series = sorted({(r.date, r.series_id) for r in recs})
    cut = int(len(series) * (1 - test_frac))
    test_ids = {s for _, s in series[cut:]}
    return [r for r in recs if r.series_id not in test_ids], [r for r in recs if r.series_id in test_ids]


def c_index(durations, events, risk) -> float:
    """Harrell's C: higher risk should rotate sooner."""
    d, e, r = map(np.asarray, (durations, events, risk))
    num = den = 0.0
    for i in range(len(d)):
        if not e[i]:
            continue
        mask = d > d[i]
        den += mask.sum()
        num += (r[i] > r[mask]).sum() + 0.5 * (r[i] == r[mask]).sum()
    return float(num / den) if den else float("nan")


def brier_at(recs: list[Record], probs, t: float) -> float:
    """Brier score for P(rotate <= t); records censored before t are excluded."""
    ys, ps = [], []
    for r, p in zip(recs, probs):
        if r.event and r.duration <= t:
            ys.append(1.0); ps.append(p)
        elif r.duration > t:
            ys.append(0.0); ps.append(p)
    ys, ps = np.array(ys), np.array(ps)
    return float(np.mean((ps - ys) ** 2)) if len(ys) else float("nan")


def calibration(recs: list[Record], probs, t: float, bins: int = 10) -> list[dict]:
    rows = [(p, 1.0 if (r.event and r.duration <= t) else 0.0) for r, p in zip(recs, probs)
            if (r.event and r.duration <= t) or r.duration > t]
    if not rows:
        return []
    rows.sort()
    out = []
    for chunk in np.array_split(np.array(rows), bins):
        if len(chunk):
            out.append({"predicted": float(chunk[:, 0].mean()), "observed": float(chunk[:, 1].mean()), "n": int(len(chunk))})
    return out


def evaluate(train: list[Record], test: list[Record], t: float = 6.0, **model_kw) -> dict:
    model = HazardModel(**model_kw).fit(train)
    p_model = [model.p_rotate_by(r, t) for r in test]
    risk = [model.risk_score(r) for r in test]
    # baseline 1: league KM per trigger type (no team/player info)
    km = {}
    for trig in {r.trigger for r in train}:
        sub = [r for r in train if r.trigger == trig]
        km[trig] = kaplan_meier([r.duration for r in sub], [r.event for r in sub])
    p_km = [1 - km[r.trigger].at(t) if r.trigger in km else 0.5 for r in test]
    # baseline 2: one global rate
    gkm = kaplan_meier([r.duration for r in train], [r.event for r in train])
    p_glob = [1 - gkm.at(t)] * len(test)
    return {
        "t": t,
        "n_train": len(train), "n_test": len(test),
        "c_index": {"model": c_index([r.duration for r in test], [r.event for r in test], risk),
                    "league_km": c_index([r.duration for r in test], [r.event for r in test], p_km)},
        "brier": {"model": brier_at(test, p_model, t), "league_km": brier_at(test, p_km, t),
                  "global": brier_at(test, p_glob, t)},
        "calibration": calibration(test, p_model, t),
    }, model
