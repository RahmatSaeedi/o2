"""Independent checks of the revised steam values: hand arithmetic, other programs, other formulas."""
import json
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import revised_steam as R                                    # noqa: E402
import steam                                                 # noqa: E402
from bookdata import FIELDS, problems, read                  # noqa: E402

D = lambda key: read("design", key)                          # noqa: E731


def test_first_design_is_reproduced():
    assert R.masses()[:3] == pytest.approx(D("steam_pulse_masses"), rel=1e-3)
    assert sum(R.masses()) == pytest.approx(D("steam_per_cycle_chamber"), rel=1e-3)
    first = R.day_balance(D("steam_per_cycle_chamber"), 4, D("steam_line_condensate"), 500, 0, 0)
    assert first["steam"] == pytest.approx(D("steam_design_day"), rel=1e-3)
    assert first["energy"] == pytest.approx(D("steam_electric_energy_design_day"), rel=2e-3)
    assert first["makeup"] == pytest.approx(D("makeup_water_design_day"), rel=2e-3)


def test_heating_straight_from_the_pulse_is_chapter_19():
    assert sum(R.masses(last_from_low=False)) == pytest.approx(
        read("ch19", "steam_per_cycle_chamber_from_pulse_pressure"), rel=1e-3)


def test_revised_masses_by_a_balance_of_the_whole_cycle():
    """Kettle view: condensate gives latent heat to load and doors; no use of the stage formula."""
    m, h_in = R.masses(R.SET_POINT, R.SUPPLY), steam.wet(360, 0.97).h
    dry = steam.saturated(t=135.5)
    heat = D("load_heat_capacity") * 113.5 + D("door_heat_capacity") * 45.5
    fills = 3 * D("chamber_volume") * (1 / steam.saturated(p=150).vg - 1 / steam.saturated(p=10).vg)
    fills += D("chamber_volume") * (1 / dry.vg - 1 / steam.saturated(p=10).vg)
    least = heat / (h_in - dry.hf) + fills                    # nothing boiled off between the pulses
    assert least < sum(m) < 1.25 * least


def test_times_by_hand():
    assert R.CYCLE == pytest.approx(4 * 2.5 + 3 * 1.5 + 5 + 4.25 + 3 + 20 + 2)
    assert R.OCCUPIED == pytest.approx(58.75)
    assert D("cycles_design_day") * 58.75 / (15 * 60 * 0.85) == pytest.approx(4.147, abs=1e-3)
    assert [R.whole_loads(k) for k in (4, 5, 6)] == [52, 65, 78]


def test_three_evacuations_fail_and_four_pass():
    assert R.pack_check(3) > R.PACK_LIMIT > R.pack_check(4, gas=3.5) > R.pack_check(4)
    # by hand: each more evacuation divides the air by 150/10 as long as it is little
    assert R.pack_check(3) / R.pack_check(4) == pytest.approx(15, rel=0.01)


def test_pack_margin_is_small():
    """Four evacuations: every single unfavourable change passes with little gas and fails with gas at its limit."""
    c, lim = R.pack_cases(), R.PACK_LIMIT
    for name in ("tortuosity 2", "heating in 120 s", "1.3 x mass"):
        assert max(c[name][0], *c[name][3:]) < lim < c[name][1], name
    assert c["base"][1] < lim and c["tortuosity 2"][2] > lim      # a fifth evacuation does not remove the gas
    assert c["base"][0] == pytest.approx(R.pack_check(4), rel=1e-6)


def test_band_of_start_gaps_by_hand():
    """Heating 24.5 to 29.5, first pulse 12.5 to 14: they meet for 24.5 - 14 < gap < 29.5 - 12.5."""
    m = R.masses(R.SET_POINT, R.SUPPLY)
    assert R.bad_band(m) == (24.5 - 14, 29.5 - 12.5)
    assert R.overlap(10, m)[0] < 160


def test_starts_limit_the_loads():
    assert read("revised_steam", "starts_per_day_limit") == 64 < R.whole_loads(5)
    assert read("revised_steam", "least_filling_start_interval") == pytest.approx(367.07 / 512, abs=1e-3)


def test_morning_of_five_machines():
    warm, test_cycle, pipes = 4.6, 9.7, 3.8                    # printed by chapter 23
    assert R.morning(4) == pytest.approx(61.1, abs=0.05)
    assert R.morning(5) == pytest.approx(5 * (warm + test_cycle) + pipes, abs=0.3)


def test_relief_valve_closes_above_the_normal_pressure():
    assert R.SUPPLY - D("atmospheric_pressure_kabul") < R.CLOSED_AGAIN < R.RELIEF_SET_GAUGE
    assert 1 - R.CLOSED_AGAIN / R.RELIEF_SET_GAUGE < 0.07


def test_overlap_by_hand():
    m = R.masses(R.SET_POINT, R.SUPPLY)
    # heating runs from 24.5 to 29.5 min; the first pulse of the next machine from 14 + 12.5 to 14 + 14
    assert R.overlap(14, m)[1] == pytest.approx(1.5)
    assert R.overlap(14, m)[0] == pytest.approx(m[0] * 40 + m[3] * 12)
    assert R.overlap(17, m)[1] == 0 and R.overlap(16.5, m)[1] == pytest.approx(0.5)


@pytest.mark.parametrize("machines", (4, 5))
def test_day_against_the_minute_clock(machines):
    starts, _ = R.day(machines)
    other, _ = R.sched.minute_clock(R.sched.UNITS, R.sched.PROFILE, machines, R.OCCUPIED,
                                    R.sched.PER_LOAD, R.START_INTERVAL)
    assert len(starts) == len(other) == D("cycles_design_day")
    assert abs(starts[-1] - other[-1]) <= 2


def test_relief_flow_against_the_rule_of_napier():
    """Napier: W (lb/h) = 51.5 A (in2) P (psia) for dry steam, choked."""
    p, area = 1.1 * 300 + D("atmospheric_pressure"), 100.0
    napier = 51.5 * area / 645.16 * p / 6.894757 * 0.45359 * R.RELIEF_CD
    assert R.nozzle_flow(area, R.RELIEF_CD, p, D("atmospheric_pressure")) == pytest.approx(napier, rel=0.04)


def test_supply_pressure_lies_between_its_two_limits():
    for site in ("atmospheric_pressure", "atmospheric_pressure_kabul"):
        assert R.SUPPLY - D(site) < R.RELIEF_SET_GAUGE < 400 - D(site)
    assert steam.p_sat(R.SET_POINT) < R.SUPPLY


def test_reserve_against_chapter_23():
    s, t = steam.saturated(p=800), steam.saturated(p=650)
    assert 300 * (s.hf - t.hf) / D("generator_heat_per_kg") == pytest.approx(4.63, abs=0.01)


def test_records():
    with open(os.path.join(HERE, "expected", "handover.json"), encoding="utf-8") as fh:
        records = json.load(fh)
    assert len(records) > 40
    for key, rec in records.items():
        assert not problems(rec) and all(f in rec for f in FIELDS), key
        assert "value" in rec["note"], key                    # the note names the first value
    assert math.isclose(records["cycle_time"]["value"] + 10, records["sterilizer_occupied_time"]["value"])
