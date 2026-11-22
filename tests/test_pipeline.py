import math

import numpy as np
import pytest

from bait.interp import first_crossing, position_at
from bait.model import Sample
from bait.survival import HazardModel, kaplan_meier, wilson
from bait.synthetic import SITES, make_league
from bait.triggers import rotation_records
from bait.validate import c_index, split_forward
from bait.zones import site_zones


@pytest.fixture(scope="module")
def league():
    rounds, players, prop = make_league(n_teams=6, n_series=40, seed=3)
    zones = site_zones(rounds)
    recs = [rec for r in rounds for rec in rotation_records(r, zones)]
    return rounds, players, prop, zones, recs


def test_zones_recover_sites(league):
    _, _, _, zones, _ = league
    assert [z.name for z in zones] == ["A", "B"]
    for z in zones:
        sx, sy = SITES[z.name]
        assert math.hypot(z.cx - sx, z.cy - sy) < 300


def test_interpolation_respects_gap_cap():
    tr = [Sample(0, 0, 0), Sample(2, 200, 0), Sample(10, 1000, 0)]
    assert position_at(tr, 1.0, max_gap_s=3) == (100.0, 0.0)
    assert position_at(tr, 5.0, max_gap_s=3) is None  # 8 s gap: unknown, not invented


def test_crossing_interval_censored_when_gap_long():
    tr = [Sample(0, 0, 0), Sample(1, 0, 0), Sample(9, 2000, 0)]
    cr = first_crossing(tr, 0.5, 20, lambda x, y: x > 1000, max_gap_s=3)
    assert cr is not None and not cr.exact and cr.t_lo == 1 and cr.t_hi == 9


def test_kaplan_meier_textbook():
    km = kaplan_meier([1, 2, 2, 3, 4], [1, 1, 0, 1, 0])
    assert km.at(1) == pytest.approx(0.8)
    assert km.at(2) == pytest.approx(0.6)
    assert km.at(3) == pytest.approx(0.3)


def test_wilson_bounds():
    lo, hi = wilson(7, 10)
    assert 0.39 < lo < 0.7 < hi < 0.92


def test_records_include_censored_rounds(league):
    *_, recs = league
    assert any(not r.event for r in recs), "rounds with no rotation must be kept as censored"
    assert {r.censor_reason for r in recs if not r.event} <= {"round_end", "death", "plant_at_anchor"}


def test_split_never_splits_a_series(league):
    *_, recs = league
    tr, te = split_forward(recs)
    assert not ({r.series_id for r in tr} & {r.series_id for r in te})
    assert max(r.date for r in tr) <= min(r.date for r in te)


def test_model_recovers_player_speed_ordering(league):
    _, players, prop, _, recs = league
    m = HazardModel().fit(recs)
    by_player = {}
    for r in recs:
        if r.trigger == "util2":
            by_player.setdefault(r.player, r)
    ps = sorted(by_player)
    pred = [m.p_rotate_by(by_player[p], 6.0) for p in ps]
    true = [prop[p] for p in ps]
    rho = np.corrcoef(np.argsort(np.argsort(pred)), np.argsort(np.argsort(true)))[0, 1]
    assert rho > 0.6


def test_c_index_perfect_and_random():
    d = [1, 2, 3, 4]; e = [1, 1, 1, 1]
    assert c_index(d, e, [4, 3, 2, 1]) == 1.0
    assert c_index(d, e, [1, 1, 1, 1]) == 0.5
