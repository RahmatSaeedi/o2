"""Chapter 20: hand values, the project values reproduced, and second roads."""
import math
import os
import random
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import ch20_demand as de  # noqa: E402
import ch20_options as op  # noqa: E402
import ch20_schedule as sc  # noqa: E402
from bookdata import read  # noqa: E402
from ch20_schedule import d  # noqa: E402


def test_hand_values():
    assert sc.loads(367.07, 8, 0.85) == 54                       # 53.98 rounded up
    assert sc.machine_capacity(15, 0.85, 56) == pytest.approx(13.66, abs=0.005)
    assert sc.duty_machines(54, 13.66) == 4
    assert sc.memorandum_capacity(8, 0.5, 16, 0.55, 46) == pytest.approx(45.9, abs=0.05)
    assert op.line_wait(0.8, 56, 0) == pytest.approx(112)
    assert op.at_least(4, 5, 0.9) == pytest.approx(0.9 ** 5 + 5 * 0.9 ** 4 * 0.1)


def test_project_values_are_reproduced():
    for key, value in sc.fleet().items():
        if isinstance(value, list):
            assert value == d(key), key
        else:
            assert value == pytest.approx(d(key), rel=1e-3), key


@pytest.mark.parametrize("machines, interval", [(3, 10), (4, 10), (5, 10), (5, 14), (7, 10)])
def test_recursion_against_minute_clock(machines, interval):
    """The relation for the start of each load and a clock that knows nothing of it."""
    ready = op.READY
    a = sc.schedule(ready, machines, 56, interval, 480, grid=True)
    b, largest = sc.minute_clock(sc.UNITS, sc.PROFILE, machines, 56, sc.PER_LOAD, interval)
    assert len(a) == len(b) and max(abs(x - y) for x, y in zip(a, b)) <= 1
    if machines == 4:
        assert a == b and largest == pytest.approx(d("schedule_largest_queue"), rel=1e-3)


def test_more_machines_do_not_end_the_day_earlier():
    ends = [sc.schedule(op.READY, n, 56, 10, 480)[-1] for n in (4, 5, 10, 50)]
    assert max(ends) - min(ends) < 1e-6


def test_interval_never_acts_on_the_design_day():
    for n in (4, 5):
        assert sc.schedule(op.READY, n, 56, 10, 480) == sc.schedule(op.READY, n, 56, 0, 480)


def test_mean_wait_unit_by_unit():
    """Area between the curves against the wait of single small portions of the arrivals."""
    starts = sc.schedule(op.READY, 4, 56, 10, 480)
    total, parts = 0.0, 20000
    for i in range(parts):
        amount = sc.UNITS * (i + 0.5) / parts
        total += starts[int(amount / sc.PER_LOAD)] - sc.ready_time(amount, sc.UNITS, sc.PROFILE)
    assert total / parts == pytest.approx(sc.mean_wait(starts, sc.UNITS, sc.PROFILE, sc.PER_LOAD), rel=0.02)


def test_waiting_line_against_simulation():
    assert op.simulate_line(0.8, 56, 400000, 3) == pytest.approx(op.line_wait(0.8, 56, 0), rel=0.04)
    assert op.simulate_line(0.6, 56, 400000, 4, True) == pytest.approx(op.line_wait(0.6, 56, 1), rel=0.04)


def test_demand_closes_and_matches_the_design():
    f = de.fleet(de.STEAM, d("schedule_start_minutes"), de.JACKET * 4)
    assert max(f) == pytest.approx(d("steam_peak_minute"), rel=1e-3)
    assert max(de.moving_mean(f, 15)) == pytest.approx(d("steam_peak_quarter_hour"), rel=1e-3)
    assert sum(de.STEAM) / 60 == pytest.approx(d("steam_per_cycle_chamber"), rel=1e-3)
    assert sum(de.WATER) == pytest.approx(d("soft_water_per_cycle"), rel=1e-3)
    assert sum(de.POWER) / 60 == pytest.approx(d("electric_energy_per_cycle"), rel=1e-3)
    assert sum(de.PUMP) == pytest.approx(d("vacuum_pump_time_per_cycle"))
    assert de.shortage(f, 80 - d("steam_line_condensate")) == pytest.approx(d("generator_flash_needed"), rel=2e-3)


def test_true_flow_against_the_clock_minutes():
    """Half-minute steps show what the mean over a clock minute hides; the mass is the same."""
    starts, base = d("schedule_start_minutes"), de.JACKET * 4
    top, lasts, moving, _, f = de.true_peaks(starts, 4)
    assert top == pytest.approx(141.4 + 54.6 + 4 * 1.64, abs=0.1) and lasts == 0.5
    assert moving < top and sum(f) / 2 == pytest.approx(sum(de.fleet(de.STEAM, starts, base)))
    for interval, peak, minutes in ((10, 202.6, 1.5), (14, 202.6, 0.5), (14.5, 148.0, 1.5)):
        after = [s for s in op.after_stop(780, 840, 4, interval) if s >= 840]
        assert de.true_peaks(after, 4)[:2] == pytest.approx((peak, minutes), abs=0.1)


def test_last_start_rule():
    """Units are kept: what the day takes in and what is left make up the arrivals."""
    rng = random.Random(3)
    for _ in range(50):
        wait, longest, end, left = op.random_day(rng, 5, 9.9, 0, interval=14, cut=1324)
        assert 0 <= left < sc.UNITS and end > 1324 - 56
    calm = op.random_days(4, 0, 0, days=400, cut=1324)
    assert calm["end_90"] <= 1380 and calm["left_median"] < 14


def test_overlap_limit():
    top = max(f for _, _, f in de.steam_windows())
    assert de.exact_pair_peak(14.5) == pytest.approx(top)
    assert de.exact_pair_peak(14.4) > top + 50
    assert all(de.exact_pair_peak(g / 10) > top + 50 for g in range(81, 145))


def test_spare_machines_by_drawing():
    a, rng = op.machine_availability(), random.Random(5)
    seen = sum(sum(rng.random() < a for _ in range(5)) >= 4 for _ in range(200000)) / 200000
    assert seen == pytest.approx(op.at_least(4, 5, a), abs=6e-4)


def test_planned_service_and_revised_cycle():
    a, s = op.machine_availability(), 5 * 8 / 350
    mixed = (1 - s) * op.at_least(4, 5, a) + s * op.at_least(4, 4, a)
    assert mixed == pytest.approx(0.9908, abs=5e-5)
    assert mixed == pytest.approx(read("revised_steam", "sterilizer_group_availability"), abs=5e-5)
    occupied = 56 + 2.5 + 0.25                                     # fourth evacuation, equilibration
    assert occupied == read("revised_steam", "sterilizer_occupied_time")
    # first pulse 12.5-14; heating 24.5-29.5: they meet while 14 + gap > 24.5 and 12.5 + gap < 29.5
    assert [24.5 - 14, 29.5 - 12.5] == read("revised_steam", "start_interval_band_with_overlap")
    for n, name in ((4, "four"), (5, "five"), (6, "six"), (7, "seven")):
        whole = int(n * 765 / occupied)
        assert 367.07 / whole / 8 == pytest.approx(read("revised_steam", f"least_filling_{name}_machines"), abs=1e-4)


def test_design_units_and_growth():
    assert op.design_units(op.BASE) == pytest.approx(sc.UNITS, rel=1e-4)
    y = op.growth_years(4)
    assert 219 * 1.02 ** y * 1.25 * 1.1 / 6.8 / 13.661 == pytest.approx(4, rel=1e-3)


def test_chamber_programs_give_the_project_cycle():
    assert op.steam_of_load(8) == pytest.approx(d("steam_per_cycle"), rel=1e-3)
    assert math.isclose(op.chamber_option(2)["volume"], d("chamber_volume"), rel_tol=1e-3)
