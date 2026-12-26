"""Chapter 15: every formula against a hand value, the project numbers or a second route."""
import os
import statistics
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch15_workload as wl  # noqa: E402
from bookdata import constant, read  # noqa: E402


def test_against_the_project_numbers():
    w = wl.workload(wl.inputs())
    for mine, key in dict(cases="cases_per_day", surgery="units_surgery_per_day", wards="units_wards_per_day",
                          today="units_per_day", growth="workload_growth_factor", year="units_per_day_design_year",
                          peak="units_peak_day", design="units_design_day").items():
        assert w[mine] == pytest.approx(read("design", key), rel=1e-4)
    for case in ("low", "high"):
        v = wl.workload(wl.inputs(case))
        assert v["today"] == pytest.approx(read("design", f"units_per_day_{case}"), rel=1e-4)
        assert v["design"] == pytest.approx(read("design", f"units_design_day_{case}"), rel=1e-4)


def test_growth_year_by_year():
    units = 219.0
    for _ in range(10):
        units *= 1.02
    assert wl.workload(wl.inputs())["year"] == pytest.approx(units)


def test_planning_note_reproduces_its_own_example():
    """500 cases a week and 2500 beds give 57.5 m3 a week in the note, 192 cycles of 0.6 m3 half full."""
    volume = 500 * constant("planning_chamber_volume_per_case") + 2500 * constant("planning_chamber_volume_per_bed_week")
    assert volume == pytest.approx(57.5)
    assert volume / 0.6 / constant("planning_chamber_filling") == pytest.approx(191.66, abs=0.02)
    assert 500 * constant("planning_pack_hours_per_case") + 2500 * constant("planning_pack_hours_per_bed_week") == 750


def test_spread_against_single_operations():
    s, k = wl.day_spread(), wl.peak_check()
    days = wl.simulated_days(4000)
    assert statistics.fmean(days) == pytest.approx(s["mean"], abs=1.2)
    assert statistics.stdev(days) == pytest.approx(s["sd"], rel=0.06)
    first = wl.simulated_days(4000, extra=constant("elective_admission_monday_excess_seven_day_mean"), seed=2)
    over = sum(d > k["limit"] for d in first) / len(first)
    assert abs(over - k["p1"]) < 0.02          # the drawn days are a little skew


def test_the_uneven_week_keeps_its_mean():
    k = wl.peak_check()
    assert (50 * k["first"] + 300 * k["other"]) / 350 == pytest.approx(wl.day_spread()["mean"])
    level = wl.one_percent_level(0.0)                       # an even week: one normal curve, 2.326 deviations
    assert level == pytest.approx(219 + 2.3263 * wl.day_spread()["sd"], abs=0.01)
    assert level < wl.one_percent_level(0.13) < wl.one_percent_level(0.20) < 219 * 1.25


def test_sample_size_by_repeated_counts():
    import random
    rng, n = random.Random(3), round(wl.operations_to_count(0.25))
    means = [statistics.fmean(rng.gammavariate(25 / 9, 0.9) for _ in range(n)) for _ in range(1500)]
    inside = sum(abs(m - 2.5) < 0.25 for m in means) / len(means)
    assert 0.93 < inside < 0.97


def test_waiting_units_by_hand():
    """Four sterilizers: the queue grows from 11 to 18 h only."""
    d = read("design", "units_design_day")
    q = wl.fluid(d, 4)
    by_hand = d * (.08 + .09 + .10 * 3 + .09 + .08) - 7 * q["rate"]
    assert q["most"] == pytest.approx(by_hand, rel=2e-3)
    q3 = wl.fluid(d, 3)
    assert q3["most"] == pytest.approx(d * .78 - 9 * q3["rate"], rel=2e-3)


def test_lost_time_makes_the_queue_longer():
    """With 85 % of the time the queue grows from 10 to 19 h; the day's capacity is that of the fleet formula."""
    d, usable = read("design", "units_design_day"), read("design", "sterilizer_time_efficiency")
    q = wl.fluid(d, 4, usable=usable)
    assert q["most"] == pytest.approx(d * .78 - 9 * q["rate"], rel=2e-3)
    assert 15 * q["rate"] == pytest.approx(wl.capacity(4), rel=1e-4)


def test_whole_loads_leave_no_margin():
    x = wl.inputs()
    limit = wl.units_per_case_limit(wl.whole_load_capacity(4))
    for units, machines in ((limit - 0.001, 4), (limit + 0.001, 5)):
        assert wl.loads(wl.workload({**x, "units_per_case": units})["design"], 0.85)[1] == machines


def test_least_filling_against_the_revised_design():
    for n, name in ((4, "four"), (5, "five"), (6, "six"), (7, "seven")):
        assert wl.least_filling(n, revised=True) == pytest.approx(
            read("revised_steam", f"least_filling_{name}_machines"), abs=1e-3)
        assert wl.loads(wl.workload(wl.inputs())["design"], wl.least_filling(n))[1] == n
    assert wl.whole_loads(4) == 54 and wl.whole_loads(4, True) == 52


def test_waiting_units_against_the_minute_schedule():
    """Chapter 20 starts whole loads; its queue may exceed the steady stream by about one load."""
    d = read("design", "units_design_day")
    extra = read("design", "schedule_largest_queue") - wl.fluid(d, 4)["most"]
    assert 0 < extra < 1.5 * read("design", "units_per_cycle")


def test_loads():
    assert wl.loads(read("design", "units_design_day"), 0.85) == (read("design", "cycles_design_day"),
                                                                read("design", "sterilizers_duty"))
    assert wl.loads(100, 0.5)[0] == 25


def test_sensitivity_and_limits():
    x = wl.inputs()
    w = wl.workload(x)
    up = wl.workload({**x, "units_per_case": x["units_per_case"] * 1.01})["design"]
    assert (up / w["design"] - 1) / 0.01 == pytest.approx(w["surgery"] / w["today"], rel=1e-6)
    t = wl.together()
    assert t["low"] < t["rss_low"] < w["design"] < t["rss_high"] < t["high"]
    none = wl.workload({**x, "workload_growth_rate": 0, "peak_day_factor": 1, "emergency_reserve_fraction": 0})
    assert none["design"] == none["today"]


def test_groups_of_operations():
    """Variance inside plus between the groups = variance of the mixture, counted item by item."""
    import ch15_exercises as ex
    items = [1.0, 2.0] * 35 + [3.0, 6.6] * 15              # two groups with means 1.5, 4.8 and sd 0.5, 1.8
    m, inside, between = ex.groups((.7, .3), (1.5, 4.8), (.5, 1.8))
    assert statistics.fmean(items) == pytest.approx(m)
    assert statistics.pvariance(items) == pytest.approx(inside + between)
