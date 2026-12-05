"""Canonical, data-source-agnostic round representation.

Both the GRID reader and the synthetic generator produce these objects, so every
downstream step (zones, triggers, survival) is tested without GRID data.
"""
from __future__ import annotations

from dataclasses import dataclass, field

Vec = tuple[float, float]


@dataclass
class Player:
    id: str
    name: str
    team: str
    agent: str = ""
    role: str = ""  # duelist / initiator / controller / sentinel


@dataclass
class Sample:
    t: float  # seconds since barriers dropped (round clock start)
    x: float
    y: float


@dataclass
class Cast:
    t: float
    player: str
    x: float
    y: float
    ability: str = ""


@dataclass
class Kill:
    t: float
    killer: str
    victim: str
    x: float  # victim position
    y: float


@dataclass
class Plant:
    t: float
    player: str
    x: float
    y: float


@dataclass
class Round:
    series_id: str
    game_id: str
    map: str
    number: int
    attack_team: str
    defense_team: str
    end_t: float
    players: dict[str, Player]
    tracks: dict[str, list[Sample]] = field(default_factory=dict)
    casts: list[Cast] = field(default_factory=list)
    kills: list[Kill] = field(default_factory=list)
    plant: Plant | None = None
    winner: str = ""
    low_rate: bool = False  # 1 Hz series flagged by the supplement
    date: str = ""  # ISO date, used for forward-in-time validation
    t0_abs: float = 0.0  # UTC epoch seconds of barrier drop (round clock 0)
    n_supp: int = 0      # position samples added from the ability supplement
    patch: str = ""      # game patch, when available

    def defenders(self) -> list[str]:
        return [p for p, pl in self.players.items() if pl.team == self.defense_team]

    def attackers(self) -> list[str]:
        return [p for p, pl in self.players.items() if pl.team == self.attack_team]

    def death_time(self, player: str) -> float | None:
        for k in self.kills:
            if k.victim == player:
                return k.t
        return None
