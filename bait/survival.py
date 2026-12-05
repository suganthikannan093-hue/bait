"""Survival models for time-to-rotate.

* Kaplan-Meier with Greenwood bands: the evidence layer coaches see.
* Discrete-time hazard model: L2-regularised weighted logistic regression on
  person-period data, with stronger shrinkage on team/player offsets (partial
  pooling towards the league baseline). Interval-censored events are spread
  over the bins of their bracket (fractional weights).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .triggers import Record, TRIGGER_TYPES


# ---------------------------------------------------------------- Kaplan-Meier
@dataclass
class KM:
    times: list[float]
    surv: list[float]
    lo: list[float]
    hi: list[float]
    n: int
    events: int

    def at(self, t: float) -> float:
        s = 1.0
        for ti, si in zip(self.times, self.surv):
            if ti <= t:
                s = si
            else:
                break
        return s


def kaplan_meier(durations, events) -> KM:
    d = np.asarray(durations, float)
    e = np.asarray(events, bool)
    order = np.argsort(d)
    d, e = d[order], e[order]
    s, var_sum = 1.0, 0.0
    times, surv, lo, hi = [0.0], [1.0], [1.0], [1.0]
    at_risk = len(d)
    i = 0
    while i < len(d):
        t = d[i]
        j = i
        while j < len(d) and d[j] == t:
            j += 1
        di = int(e[i:j].sum())
        if di > 0 and at_risk > 0:
            s *= 1 - di / at_risk
            if at_risk > di:
                var_sum += di / (at_risk * (at_risk - di))
            se = s * math.sqrt(var_sum)
            times.append(float(t)); surv.append(s)
            lo.append(max(0.0, s - 1.96 * se)); hi.append(min(1.0, s + 1.96 * se))
        at_risk -= j - i
        i = j
    return KM(times, surv, lo, hi, int(len(d)), int(e.sum()))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


# ------------------------------------------------------- discrete-time hazard
@dataclass
class HazardModel:
    bin_s: float = 0.5
    horizon_s: float = 30.0
    l2_fixed: float = 1.0
    l2_group: float = 25.0      # shrinkage on team/player offsets (partial pooling)
    imputations: int = 4
    groups: bool = True         # False = league norm (no team/player offsets), used for "expected" rates
    columns: list[str] = field(default_factory=list)
    group_cols: set[str] = field(default_factory=set)
    beta: np.ndarray | None = None

    @property
    def n_bins(self) -> int:
        return int(math.ceil(self.horizon_s / self.bin_s))

    # features ---------------------------------------------------------
    def _base_feats(self, r: Record) -> dict[str, float]:
        f = {f"trig={t}": float(r.trigger == t) for t in TRIGGER_TYPES[1:]}
        f["clock=" + ("early" if r.trigger_t < 20 else "mid" if r.trigger_t < 45 else "late")] = 1.0
        f[f"role={r.role or 'na'}"] = 1.0
        f[f"dist={min(int(r.dist0 // 1500), 4)}"] = 1.0          # 0-15 m, 15-30 m, ... 60 m+
        f[f"order={min(r.order, 3)}"] = 1.0
        f[f"adv={max(-2, min(2, r.alive_att - r.alive_def))}"] = 1.0
        f[f"map={r.map}"] = 1.0
        if self.groups:
            f[f"team={r.team}"] = 1.0
            f[f"player={r.player}"] = 1.0
        return f

    def _time_feats(self, b: int) -> dict[str, float]:
        # piecewise-constant baseline hazard in 2 s pieces (flexible, no shape assumption)
        piece = min(int(b * self.bin_s // 2.0), int(self.horizon_s // 2.0) - 1)
        return {f"tpiece={piece:02d}": 1.0}

    def _expand(self, recs: list[Record]):
        """Person-period expansion, aggregated over identical covariate rows (binomial counts)."""
        agg: dict[tuple, list] = {}
        nb = self.n_bins
        for r in recs:
            base = self._base_feats(r)
            if r.event and r.interval and r.t_hi > r.t_lo:
                ev_times = [r.t_lo + (k + 0.5) / self.imputations * (r.t_hi - r.t_lo) for k in range(self.imputations)]
                w = 1.0 / self.imputations
            else:
                ev_times = [r.duration]
                w = 1.0
            for et in ev_times:
                last = min(int(et // self.bin_s), nb - 1)
                for b in range(last + 1):
                    f = dict(base); f.update(self._time_feats(b))
                    key = tuple(sorted(f.items()))
                    cell = agg.setdefault(key, [f, 0.0, 0.0])
                    cell[1] += w * (1.0 if (r.event and b == last and et < self.horizon_s) else 0.0)
                    cell[2] += w
        rows = [c[0] for c in agg.values()]
        return rows, np.array([c[1] for c in agg.values()]), np.array([c[2] for c in agg.values()])

    def _matrix(self, rows: list[dict[str, float]]) -> np.ndarray:
        idx = {c: i for i, c in enumerate(self.columns)}
        X = np.zeros((len(rows), len(self.columns) + 1))
        X[:, -1] = 1.0
        for i, f in enumerate(rows):
            for k, v in f.items():
                j = idx.get(k)
                if j is not None:
                    X[i, j] = v
        return X

    # fit ---------------------------------------------------------------
    def fit(self, recs: list[Record], iters: int = 50) -> "HazardModel":
        rows, ev, w = self._expand(recs)  # ev = weighted events, w = weighted trials
        cols = sorted({k for f in rows for k in f})
        self.columns = cols
        self.group_cols = {c for c in cols if c.startswith(("team=", "player="))}
        X = self._matrix(rows)
        pen = np.array([self.l2_group if c in self.group_cols else self.l2_fixed for c in cols] + [0.0])
        beta = np.zeros(X.shape[1])
        rate = ev.sum() / max(w.sum(), 1e-9)
        beta[-1] = math.log(max(rate, 1e-3) / max(1 - rate, 1e-3))
        def objective(b: np.ndarray) -> float:  # penalised binomial log-likelihood
            eta = np.clip(X @ b, -30, 30)
            return float(ev @ eta - w @ np.logaddexp(0, eta) - 0.5 * pen @ (b * b))

        obj = objective(beta)
        for _ in range(iters):  # damped Newton / IRLS on binomial counts
            p = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
            g = X.T @ (ev - w * p) - pen * beta
            H = (X * (w * p * (1 - p))[:, None]).T @ X + np.diag(pen + 1e-6)
            step = np.linalg.solve(H, g)
            mx = np.max(np.abs(step))
            if mx > 3:
                step *= 3 / mx
            a = 1.0
            new = obj
            while a > 1e-4:  # step-halving so the objective never gets worse
                new = objective(beta + a * step)
                if new >= obj - 1e-9:
                    break
                a /= 2
            beta = beta + a * step
            obj = new
            if np.max(np.abs(a * step)) < 1e-6:
                break
        self.beta = beta
        return self

    # predict -----------------------------------------------------------
    def survival_curve(self, rec_like: Record) -> np.ndarray:
        """S(t) at the end of each bin (memoised on the covariate pattern)."""
        base = self._base_feats(rec_like)
        key = tuple(sorted(base.items()))
        cache = self.__dict__.setdefault("_curve_cache", {})
        if key in cache:
            return cache[key]
        rows = []
        for b in range(self.n_bins):
            f = dict(base); f.update(self._time_feats(b)); rows.append(f)
        h = 1 / (1 + np.exp(-np.clip(self._matrix(rows) @ self.beta, -30, 30)))
        cache[key] = np.cumprod(1 - h)
        return cache[key]

    def p_rotate_by(self, rec_like: Record, t: float) -> float:
        S = self.survival_curve(rec_like)
        b = min(int(t // self.bin_s) - 1, len(S) - 1)
        return float(1 - S[b]) if b >= 0 else 0.0

    def risk_score(self, rec_like: Record) -> float:
        """Expected rotation speed proxy for concordance: P(rotate by 10 s)."""
        return self.p_rotate_by(rec_like, 10.0)
