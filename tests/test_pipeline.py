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
    from dataclasses import replace
    template = next(r for r in recs if r.trigger == "util2")
    first = {}
    for r in recs:
        first.setdefault(r.player, r)
    ps = sorted(first)
    pred = [m.p_rotate_by(replace(template, player=p, team=first[p].team, role=first[p].role), 6.0) for p in ps]
    true = [prop[p] for p in ps]
    rho = np.corrcoef(np.argsort(np.argsort(pred)), np.argsort(np.argsort(true)))[0, 1]
    assert rho > 0.6


def test_c_index_perfect_and_random():
    d = [1, 2, 3, 4]; e = [1, 1, 1, 1]
    assert c_index(d, e, [4, 3, 2, 1]) == 1.0
    assert c_index(d, e, [1, 1, 1, 1]) == 0.5


def _rec(series, date, ev, dur, exp, trig="util1"):
    from bait.triggers import Record
    return Record(series, series + "g", "M", 1, date, "T", "p", "p", "sentinel", "A", trig, "B", 20.0,
                  dur, ev, dur, dur, False, "" if ev else "round_end", expected=exp)


def test_evidence_rule_needs_samples_and_heldout_agreement():
    from bait.cards import INSUFFICIENT, cell, split_series
    # a player who leaves far more often than league-expected, in early and late series alike
    recs = [_rec(f"s{i:02d}", f"2025-01-{i + 1:02d}", i % 4 != 0, 3.0 if i % 4 else 12.0, 0.2) for i in range(30)]
    tr, te = split_series(recs)
    assert max(r.date for r in tr) < min(r.date for r in te)
    c = cell(tr, te, "util1")
    assert c["status"] == "replicated" and c["direction"] == 1 and c["shown"]
    # same early behaviour, but the held-out series go the other way -> not shown
    flip = recs[:21] + [_rec(f"t{i}", f"2025-03-{i + 1:02d}", False, 12.0, 0.2) for i in range(9)]
    tr, te = split_series(flip)
    c = cell(tr, te, "util1")
    assert c["status"] == INSUFFICIENT and not c["shown"]
    # too few exposures -> insufficient regardless of the rate
    tr, te = split_series(recs[:10])
    assert cell(tr, te, "util1")["status"] == INSUFFICIENT


def test_utility_burst_is_one_trigger_sized_by_casts():
    from bait.model import Cast, Player, Round
    from bait.triggers import find_triggers
    from bait.zones import Zone
    z = Zone("B", 0.0, 0.0, 800.0, [], 10)
    att = {f"a{i}": Player(f"a{i}", f"a{i}", "ATT", "duelist") for i in range(5)}
    r = Round("s", "g", "M", 1, "ATT", "DEF", 60.0, att, {}, [Cast(20 + 0.5 * i, f"a{i}", 0, 0, "u") for i in range(3)]
              + [Cast(40.0, "a0", 0, 0, "u")], [], None, "")
    trigs = find_triggers(r, [z])
    assert [(t.type, t.t) for t in trigs] == [("util3", 20.0), ("util1", 40.0)]


def test_demo_patch_filter(monkeypatch, tmp_path):
    from bait import cli

    rounds, _, _ = make_league(n_series=4, maps_per_series=1, rounds_per_map=2)
    assert {r.patch for r in rounds} == {"9.10", "9.11"}
    assert all(len({r.patch for r in rounds if r.series_id == sid}) == 1
               for sid in {r.series_id for r in rounds})
    captured = []
    monkeypatch.setattr(cli, "make_league", lambda n_series: (rounds, {}, {}))
    def fake_build(selected, *args, **kwargs):
        captured.append(list(selected))
        return {"maps": {}, "summary": {}}
    monkeypatch.setattr(cli, "build", fake_build)

    cli.main(["demo", "--out", str(tmp_path), "--patch", "9.10"])
    assert captured[-1] == [r for r in rounds if r.patch == "9.10"]
    cli.main(["demo", "--out", str(tmp_path), "--patch", "99.99"])
    assert captured[-1] == []
    cli.main(["demo", "--out", str(tmp_path)])
    assert captured[-1] == rounds
