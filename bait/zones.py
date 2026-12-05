"""Site zones from clustering spike-plant positions (no hand-drawn maps, no Riot art)."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .model import Round


@dataclass
class Zone:
    name: str
    cx: float
    cy: float
    radius: float
    hull: list[tuple[float, float]]
    n_plants: int
    hold_radius: float = 0.0   # area a defender "holds" for this site (angles off the plant spots)

    def holds(self, x: float, y: float) -> bool:
        return math.hypot(x - self.cx, y - self.cy) <= self.hold_radius

    def contains(self, x: float, y: float) -> bool:
        return math.hypot(x - self.cx, y - self.cy) <= self.radius

    def dist(self, x: float, y: float) -> float:
        return math.hypot(x - self.cx, y - self.cy)


def kmeans(pts: np.ndarray, k: int, seed: int = 0, iters: int = 100) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    # k-means++ init
    centers = [pts[rng.integers(len(pts))]]
    for _ in range(1, k):
        d2 = np.min(((pts[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1)
        centers.append(pts[rng.choice(len(pts), p=d2 / d2.sum())])
    c = np.array(centers, dtype=float)
    lab = np.argmin(((pts[:, None, :] - c[None]) ** 2).sum(-1), axis=1)
    for _ in range(iters):
        lab = np.argmin(((pts[:, None, :] - c[None]) ** 2).sum(-1), axis=1)
        new = np.array([pts[lab == j].mean(0) if np.any(lab == j) else c[j] for j in range(k)])
        if np.allclose(new, c):
            break
        c = new
    return c, lab


def silhouette(pts: np.ndarray, lab: np.ndarray) -> float:
    d = np.sqrt(((pts[:, None, :] - pts[None]) ** 2).sum(-1))
    s = []
    for i in range(len(pts)):
        same = lab == lab[i]
        a = d[i, same].sum() / max(same.sum() - 1, 1)
        b = min((d[i, lab == j].mean() for j in set(lab.tolist()) if j != lab[i]), default=0.0)
        s.append(0.0 if max(a, b) == 0 else (b - a) / max(a, b))
    return float(np.mean(s))


def convex_hull(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def site_zones(rounds: list[Round], known_sites: int | None = None, margin: float = 600.0,
               max_points: int = 1500) -> list[Zone]:
    """Cluster plant positions of one map's rounds into site zones, named A, B, C left-to-right."""
    pts = np.array([(r.plant.x, r.plant.y) for r in rounds if r.plant is not None], dtype=float)
    if len(pts) < 4:
        raise ValueError("need at least 4 plants to infer site zones")
    if len(pts) > max_points:
        pts = pts[np.random.default_rng(0).choice(len(pts), max_points, replace=False)]
    ks = [known_sites] if known_sites else [2, 3]
    best = None
    for k in ks:
        c, lab = kmeans(pts, k)
        score = silhouette(pts, lab) if k > 1 else 0.0
        if best is None or score > best[0]:
            best = (score, c, lab)
    _, c, lab = best
    order = np.argsort(c[:, 0])
    zones = []
    for name, j in zip("ABC", order):
        members = pts[lab == j]
        dist = np.sqrt(((members - c[j]) ** 2).sum(-1))
        zones.append(Zone(name=name, cx=float(c[j][0]), cy=float(c[j][1]),
                          radius=float(np.percentile(dist, 90) + margin),
                          hull=convex_hull([tuple(map(float, p)) for p in members]),
                          n_plants=int(len(members))))
    for z in zones:  # hold area: generous, but never past the midpoint to the next site
        nearest = min((math.hypot(z.cx - o.cx, z.cy - o.cy) for o in zones if o is not z), default=1e9)
        z.hold_radius = float(min(max(z.radius * 1.8, 2500.0), 0.5 * nearest))
    return zones


def hold_zone(zones: list[Zone], x: float, y: float) -> Zone | None:
    inside = [z for z in zones if z.holds(x, y)]
    return min(inside, key=lambda z: z.dist(x, y)) if inside else None


def zone_of(zones: list[Zone], x: float, y: float) -> Zone | None:
    inside = [z for z in zones if z.contains(x, y)]
    return min(inside, key=lambda z: z.dist(x, y)) if inside else None
