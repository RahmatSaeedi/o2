"""Tests of chapter 40: every formula against a hand calculation or a second route."""
import math
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch40_steam as S  # noqa: E402
import ch40_water as W  # noqa: E402
import ch40_answers as A  # noqa: E402
import steam  # noqa: E402


def test_admissions_reproduce_the_design():
    assert S.admissions(8) == pytest.approx(S.admissions(), rel=1e-3)


def test_one_pulse_by_hand():
    flow = S.admissions()[0] / 1.5 * 60 + 4 * S.JACKET + S.LINE
    short = (flow - 2 * S.CAPACITY) / 60 * 1.5
    r = S.follow([0.0])
    assert r["shortage"] == pytest.approx(short, rel=0.01)
    assert r["low"] == pytest.approx(S.hand_pressure(short), abs=1.0)


def test_step_does_not_matter():
    a = S.follow([0, 0, 0, 0], step=1.0)["low"]
    assert S.follow([0, 0, 0, 0], step=0.5)["low"] == pytest.approx(a, abs=2)


def test_exact_balance_with_steam_space():
    """Closed volume, internal energy, 0.10 m3 of steam: the simple balance must be close and on the safe side."""
    m0, vs, out, feed = 300.0, 0.20, 0.5, S.H_FEED
    s0 = steam.saturated(p=800)
    volume = m0 * s0.vf + vs
    mg = vs / s0.vg
    u0 = m0 * (s0.hf - 800 * s0.vf) + mg * (s0.hg - 800 * s0.vg)
    m = m0 + mg                                     # feed replaces what leaves
    u = u0 + 3.0 * (feed - S.H_STEAM)
    lo, hi = 400.0, 800.0
    for _ in range(50):
        p = (lo + hi) / 2
        s = steam.saturated(p=p)
        g = (volume - m * s.vf) / (s.vg - s.vf)
        here = (m - g) * (s.hf - p * s.vf) + g * (s.hg - p * s.vg)
        lo, hi = (p, hi) if here < u else (lo, p)
    simple = S.hand_pressure(3.0)
    assert simple < p < simple + 8


def test_main_limit_agrees_with_design_for_small_drop():
    p2 = W.line_end(800, S.d("steam_main_flow"), 0)
    assert 800 - p2 == pytest.approx(S.d("steam_main_pressure_drop"), rel=0.05)


def test_spacing_and_restart():
    assert S.follow([0, 10, 20, 30])["low"] > 650 > S.follow([0, 0, 0, 0])["low"]


def test_vacuum_rises_are_separated():
    for leak_, water, x in ((0.1, 3.2, 0.5), (0.3, 1.0, 0.8)):
        r = [leak_ + water * (1 - x) * x ** k for k in range(3)]
        assert W.separate(*r) == pytest.approx((leak_, water, x))
    assert W.separate(0.7, 0.7, 0.7) == (0.7, 0.0, 0.0)


def test_hole_by_hand():
    grams, hole = W.leak(0.13)
    assert grams == pytest.approx(130 * 0.9569 / (287.06 * 333.15) * 1000, rel=1e-3)
    assert 0.040 * 0.6 * 90750 / math.sqrt(295.15) * math.pi / 4 * (hole / 1000) ** 2 * 60000 == pytest.approx(grams, rel=0.02)


def test_water_numbers():
    beta, kappa = W.water_numbers()
    assert 2.0e-4 < beta < 2.15e-4 and 4.4e-4 < kappa < 4.7e-4


def test_order_and_circle():
    t = {"a": (1, []), "b": (3, ["a"]), "c": (1, ["a"]), "e": (1, ["b", "c"])}
    start, finish, slack = W.order(t)
    assert finish["e"] == 5 and slack == {"a": 0, "b": 0, "c": 2, "e": 0}
    with pytest.raises(ValueError):
        W.order({"a": (1, ["b"]), "b": (1, ["a"])})


def test_baseline_removes_temperature_and_finds_loss():
    base = W.permeability(W.ro(18), 18)
    assert W.permeability(W.ro(11), 11) / base == pytest.approx(1, abs=0.01)
    assert W.permeability(W.ro(11, .85), 11) / base == pytest.approx(0.85, abs=0.01)


def test_design_pressure_reproduced():
    r = W.operate(1.2, .7, 829.14, 10, [2, 1], 3, 7.2, S.d("membrane_water_permeability"),
                  S.d("membrane_salt_permeability"), 5.8175e-05, .8, 1.5, .05)
    assert r["pressure"] == pytest.approx(S.d("first_pass_feed_pressure_winter"), rel=0.03)


def test_repeats_by_simulation():
    rng, n = random.Random(1), 10
    p = W.upper_failure(n)
    hits = sum(all(rng.random() > p for _ in range(n)) for _ in range(20000)) / 20000
    assert hits == pytest.approx(0.05, abs=0.006)


def test_floor_of_the_simultaneous_start_by_hand():
    assert S.follow([0.0] * 4)["low"] == pytest.approx(S.floor_pressure(), abs=2)


def test_power_cut_lowers_the_pressure_below_the_start_condition():
    low, back = S.outage()
    assert low == pytest.approx(740, abs=2) and back == pytest.approx(1.0, abs=0.1)


def test_one_of_three_lost_is_never_worse_than_two():
    usual = [14.0 * i for i in range(4)]
    two = S.follow(usual, 2)["low"]
    assert min(S.follow(usual, 3, lose=x)["low"] for x in range(0, 60, 3)) >= two - 0.5


def test_critical_path_changes_with_the_tanks():
    both, one = (W.order(W.real_tasks(k)) for k in (2, 1))
    assert both[2]["tank_rinse"] == pytest.approx(0) and both[2]["ro_24h"] > 3
    assert one[2]["ro_24h"] == pytest.approx(0) and one[2]["tank_rinse"] > 7


def test_fills():
    assert W.fills_needed(50, 0.1, 0.05) == 3 and W.fills_needed(50, 0.13, 0.05) == 2


def test_revised_cycle_by_hand_and_with_the_heater_band():
    """Full power: 1.5 min of pulse on heating. With the band: the printed result of companion/revised_steam."""
    for g, printed in ((2, 675), (3, 734)):
        low, peak = A.revised_low(g, 0)
        assert low == pytest.approx(S.hand_pressure((peak - g * S.CAPACITY) * 1.5 / 60, g), abs=1.0)
        assert A.revised_low(g)[0] == pytest.approx(printed, abs=1.5)
