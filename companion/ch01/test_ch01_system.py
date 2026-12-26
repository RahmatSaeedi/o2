"""Tests of chapter 1. Each says what differs from the program it checks."""
import math
import random
import sys

import pytest

sys.path.insert(0, __file__.rsplit("test_", 1)[0])
import ch01_system as c  # noqa: E402

r = c.r


def test_water_by_hand():
    # typed from the printed table of the lesson, not from the program
    w = c.water_per_unit()
    assert w["permeate"] == pytest.approx((10 + 1.759) * 1.03, abs=2e-3)
    assert w["soft"] == pytest.approx(12.112 / 0.70 + 152.5 / 6.8 + 100.17 / 6.8 + 25, abs=5e-3)
    assert w["raw"] == pytest.approx(82.4, abs=.1)


def test_unit_and_fixed_parts_give_the_projects_own_day():
    # independent sums made by companion/design: whole-day permeate and softened water
    fixed, pt, pu, n = c.permeate_terms()
    assert fixed + pt * n + pu * r("units_design_day") == pytest.approx(r("permeate_design_day"), rel=1e-3)
    day = (fixed + pt * n) / r("first_pass_recovery") - r("second_pass_concentrate_design_day")
    day += c.water_per_unit()["soft"] / 1000 * r("units_design_day")
    assert day == pytest.approx(r("softened_water_design_day"), rel=1e-3)


def test_limits_by_hand():
    lim = c.limits()
    assert lim["sterilizers"] == pytest.approx(4 * 900 * .85 / 56 * 6.8, abs=.1)
    assert lim["crew"] == pytest.approx(900 * .85 / 10 * 6.8, abs=.1)
    assert lim["ro"] == pytest.approx((21.6 - 16.18) / .012112, abs=.5)
    assert lim["softener"] == pytest.approx((55.89 - 17.99) / .07946, abs=1)


def test_revised_limits_by_hand():
    # typed from the printed scope section
    assert c.revised_limits() == pytest.approx((4 * 765 / (58.75 / 6.8), 765 / (14 / 6.8)), abs=.1)


def test_minimum_is_the_largest_day_that_all_parts_survive():
    # searches day by day instead of taking a minimum
    lim, day = c.limits(duty=6), 0
    while all(day + 1 <= v for v in lim.values()):
        day += 1
    assert day == math.floor(c.weakest(lim)[1]) == 447


def test_schedule_reproduces_the_project():
    end, q15, loads = c.schedule(r("units_design_day"), 4)
    assert loads == r("cycles_design_day")
    assert end == pytest.approx(r("schedule_last_load_end"), abs=.01)
    assert q15 == pytest.approx(r("steam_peak_quarter_hour"), rel=1e-3)


def test_tank_reproduces_the_project():
    d, res, day = c.tank_deficit(r("units_design_day"))
    assert (d, res) == pytest.approx((r("tank_balancing_volume"), r("tank_reserve_volume")), rel=1e-3)
    assert c.tank_deficit(434.1)[2] == pytest.approx(16.18 + 434.1 * .012112, abs=.01)


def test_miss_by_drawing():
    # draws packs instead of multiplying chances
    rng = random.Random(4)
    hit = sum(all(rng.random() >= .02 for _ in range(30)) for _ in range(20000)) / 20000
    assert hit == pytest.approx(c.miss(.02, 30), abs=.012)


def test_redundancy_by_enumeration():
    a, total = .9, 0.
    for state in range(32):
        up = bin(state).count("1")
        if up >= 4:
            total += a ** up * (1 - a) ** (5 - up)
    assert c.at_least(4, 5, a) == pytest.approx(total)


def test_series():
    assert c.series() == pytest.approx(r("sterile_service_availability"), rel=1e-4)


def test_answers_by_hand():
    import ch01_answers as a
    assert a.CLINIC == pytest.approx({"sterilizers": 106.7, "steam": 127.3, "water": 73.3}, abs=.1)
    assert a.raw_with() == pytest.approx(82.445, abs=.01)
    assert a.raw_with(.6) == pytest.approx((12.112 / .6 + 62.157) * 1.03757, abs=.02)
    assert a.hours(434.12, 84) == pytest.approx((5.798 + 84 * .1442 + 434.12 * .012112) / 1.2, abs=.01)


def test_need_at_opening_by_hand():
    # 219 units a day now and 4 rooms x 4 cases x 2.5 units; the design day adds the growth of ten years
    assert c.need_with_rooms(growth=1) == pytest.approx((219 + 40) * 1.25 * 1.1, abs=.2)
    assert c.need_with_rooms() == pytest.approx(r("units_design_day") + c.new_rooms(4)[1], rel=1e-3)


def test_stored_steam():
    # by hand: two minutes at 60 kg/h above the net flow leave 2 kg missing; then the project's own day
    net = 80 - r("steam_line_condensate")
    assert c.stored_steam_needed([0, net + 60, net + 60, net - 30, 0]) == pytest.approx(2.0)
    assert c.stored_steam_needed(c.day_flow(r("units_design_day"), 4)[1]) == pytest.approx(r("generator_flash_needed"), rel=1e-3)


def test_one_more_unit_takes_no_jacket_steam():
    # the mean unit and the extra unit differ, but by less than 2 percent of the make-up
    extra = 11.286 / 6.8 * (1 + r("blowdown_fraction"))
    assert c.chamber_steam_per_unit() * (1 + r("blowdown_fraction")) == pytest.approx(extra, abs=1e-3)
    assert 0 < c.water_per_unit()["steam"] - extra < .03
