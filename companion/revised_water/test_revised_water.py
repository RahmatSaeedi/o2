"""Independent checks: hand formulas, the other membrane program, small simulations."""
import json
import math
import os
import random
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
sys.path[:0] = [HERE, UP, os.path.join(UP, "design")]
import revised_water as R                                            # noqa: E402
import design_membrane as DM                                         # noqa: E402
from bookdata import problems, read                                  # noqa: E402

with open(os.path.join(HERE, "expected", "handover.json"), encoding="utf-8") as fh:
    BOOK = json.load(fh)


def v(key):
    return BOOK[key]["value"]


def d(key):
    return read("design", key)


def test_records_are_complete():
    assert BOOK and not [k for k, r in BOOK.items() if problems(r)]


@pytest.mark.parametrize("site,y", [("", 0.70), ("_kabul", 0.60)])
def test_pressure_with_the_design_program(site, y):
    """The march of companion/design is other code than the one of chapter 28."""
    pi = d("softened_osmotic_pressure" + site) / d("softened_tds" + site)
    r = DM.operate(1.2, y, R.S.feed_mix(site)[1], d("raw_water_temperature_winter" + site), [1, 1, 1], 3,
                   7.2, d("membrane_water_permeability"), d("membrane_salt_permeability"), pi, 0.80, 1.5, 0.05)
    assert r["pressure"] == pytest.approx(v("first_pass_feed_pressure_winter" + site), rel=2e-3)


def test_every_element_inside_the_limits():
    for site in ("", "_kabul"):
        for _, e in R.line_of_nine(site)["run"]:
            assert e["qc"] >= 0.70 - 1e-6 and e["y"] <= 0.17
        assert v("first_pass_highest_element_recovery" + site) == pytest.approx(max(e["y"] for _, e in R.line_of_nine(site)["run"]), rel=1e-3)


def test_pressures_are_in_order():
    need = max(v("first_pass_feed_pressure_winter_fouled"), v("first_pass_feed_pressure_winter_fouled_kabul"))
    assert need < v("high_pressure_stop") < v("highest_skid_pressure") < v("highest_skid_pressure_booster_shut")
    assert v("highest_skid_pressure_booster_shut") < v("high_pressure_pipe_design_pressure") < 2.07


def test_pump_by_hand():
    """23 stages of the read curve: 6.72 m each at zero flow, 112.0/19 m at 2.0 m3/h."""
    assert v("highest_skid_pressure") == pytest.approx(0.20 + 23 * 6.72 * 9.80665 * 999.8 / 1e6, abs=0.002)
    need = (1.3589 - 0.20) * 1e6 / (999.9 * 9.80665)
    assert v("high_pressure_pump_margin_kabul") == pytest.approx(23 * 112.0 / 19 / need - 1, abs=0.002)
    assert 19 * 112.0 / 19 < need                                    # the first pump is too weak in Kabul


def test_day_of_the_second_pass_by_hand():
    c = 1.55 * 0.15 / 0.85
    more = (read("revised_steam", "makeup_water_design_day") - d("makeup_water_design_day")) / 1000
    day = d("permeate_design_day") + 1.03 * (5.25 * c + more)        # 7 h x 0.75 more, and the generators
    assert v("permeate_design_day") == pytest.approx(day, rel=2e-4)
    assert v("second_pass_concentrate_returned") + v("second_pass_concentrate_drained") == pytest.approx(24 * c, rel=1e-4)
    assert v("second_pass_concentrate_drained") == pytest.approx((24 - day / 1.2) * c, rel=1e-3)


def test_tank_salt_in_small_steps():
    """Mixed tank followed for 40 days with even flows, against the closed balance (summer)."""
    c1, day, v_tank = v("first_pass_permeate_tds"), v("permeate_design_day"), 8.5
    back, c = 1.55 * 24 - d("dialysis_water_design_day"), c1
    for _ in range(40 * 24 * 60):
        c += (day * c1 + back * 0.03 * c - (day + back) * c) / v_tank / 1440
    assert c == pytest.approx(v("tank_tds_summer"), rel=0.02)        # c1 falls a little with the cleaner feed


@pytest.mark.parametrize("site,hard,fresh,process", [("", .26838, 1.2 / .7, 22.821 + .675), ("_kabul", .48007, 2.0, 22.251 + .675)])
def test_water_balance_by_streams(site, hard, fresh, process):
    """Raw water must equal everything that leaves the plant room."""
    day = v("permeate_design_day")
    drain = day * (fresh / 1.2 - 1)                                  # first-pass concentrate
    used = day - v("second_pass_concentrate_returned")               # permeate that does not come back
    washes = 2 * math.pi / 4 * .36 * 50 / 6 + v("filter_design_flow" + site) / 6
    soft = drain + used + process
    raw = soft * (1 + hard / 50 * 7) + washes
    assert raw == pytest.approx(v("raw_water_design_day" + site), rel=2e-4)


def test_contact_time_and_wash():
    assert v("carbon_contact_time_second_pass_off") == pytest.approx(0.340 * 0.60 / 1.2 * 60, abs=0.01)
    assert v("carbon_contact_time_first_winter") == pytest.approx(20.4 / (1.2 / .65 - 1.55 * .15 / .85), abs=0.01)
    assert v("carbon_contact_time_second_pass_off_kabul") >= 10
    assert v("filter_backwash_flow") == pytest.approx(math.pi * 0.3 ** 2 * 50, rel=1e-4)
    assert v("drain_flow_backwash_evening") < 20.0


def test_suction_limit_protects_the_pipe():
    shut = v("highest_skid_pressure") - 0.20
    assert shut + v("pump_suction_pressure_limit") < v("high_pressure_pipe_design_pressure")
    assert shut + 0.25 + 0.142 > v("high_pressure_pipe_design_pressure")          # raw water 0.25 and booster, no limit


def test_two_drain_settings():
    """Above the trip the wall silica stays below the solubility while the second pass stands."""
    for s, qp in (("", 1.2), ("_kabul", 1.0)):
        trip = v("drain_flow_trip_second_pass_off" + s)
        _, wall, sol = R.silica_at_wall(s, False, qp, qp / (qp + trip))
        assert wall < sol and trip < v("drain_flow_alarm_second_pass_off" + s) < v("drain_flow_second_pass_off" + s)
    assert v("drain_flow_trip_second_pass_off") > v("drain_flow_first_winter")     # Herat: one setting cannot serve both


def test_highest_need_stays_below_the_stop():
    assert v("first_pass_feed_pressure_first_winter_fouled_kabul") < v("high_pressure_stop")


def test_first_housing_by_hand():
    """Three elements of 0.012 (mean flow)^1.7 MPa; whole pump flow in one housing."""
    total, q = 0.0, 2.0
    for _, e in R.line_of_nine("_kabul")["run"][:3]:
        total += 12 * ((e["q"] + e["qc"]) / 2) ** 1.7
    assert total == pytest.approx(v("first_housing_pressure_drop_kabul"), rel=1e-3)
    assert 1.15 * 113 < 200


def test_energy_of_the_whole_day():
    total = read("revised_steam", "steam_electric_energy_design_day") + 54 * 2.056 + v("water_plant_energy_design_day")
    assert total == pytest.approx(v("electric_energy_design_day"), abs=0.5)


def test_silica_factor_by_hand():
    """Sh = 0.065 Re^0.875 Sc^0.25 written out for the last element in Herat."""
    e = R.line_of_nine("")["run"][-1][1]
    t = 283.15
    nu, mu, mu25 = 1.3065e-6, 1.3060e-3, 0.8900e-3
    diff = 1.1e-9 * t / 298.15 * mu25 / mu
    u = (e["q"] + e["qc"]) / 2 * 37 / 7.2 / 3600 / (18.5 * 0.71e-3 * 0.89)
    k = 0.065 * (u * 1e-3 / nu) ** 0.875 * (nu / diff) ** 0.25 * diff / 1e-3
    assert math.exp(e["j"] / 3.6e6 / k) == pytest.approx(v("silica_polarisation_factor"), rel=5e-3)
    for s in ("", "_kabul"):
        assert v("silica_wall_ratio_first_winter" + s) < 1 < v("silica_wall_ratio_design" + s) < 1.05


def test_second_line_by_simulation():
    """Two lines with random failures: hours a year with neither at work."""
    rng, years, both, common = random.Random(4), 40000, 0.0, 0.0
    hours = years * 8760.0
    free, last = [0.0, 0.0], []
    for _ in range(2):
        t, spans = 0.0, []
        while t < hours:
            t += rng.expovariate(0.95 / 6000)
            r = rng.expovariate(1 / 8)
            spans.append((t, t + r))
            t += r
        last.append(spans)
    i = j = 0
    while i < len(last[0]) and j < len(last[1]):
        a, b = last[0][i], last[1][j]
        both += max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
        i, j = (i + 1, j) if a[1] < b[1] else (i, j + 1)
    common = 0.05 * 8 / 6008 * 8760
    gain = 11.664 - (both / years + common)
    better = d("sterile_service_availability") * (1 + gain / 8760 / (1 - 8 / 6008))
    assert better == pytest.approx(v("sterile_service_availability_second_line"), abs=2e-5)


def test_energy_by_hand():
    run = v("first_pass_run_hours_design_day")
    first = v("first_pass_pump_power") * run
    total = first + 24 * d("second_pass_pump_power") + 24 * d("rinse_loop_pump_power")
    assert total == pytest.approx(v("water_plant_energy_design_day"), rel=1e-3)
    hydraulic = 1.9 / 3600 * (v("first_pass_feed_pressure_winter") - 0.20) * 1000
    assert hydraulic / v("first_pass_pump_power") == pytest.approx(v("high_pressure_pump_efficiency"), rel=1e-3)


def test_drain_flows_of_the_first_winter():
    for site, normal in (("", 1.2 * 0.35 / 0.65), ("_kabul", 1.2 * 0.45 / 0.55)):
        assert v("drain_flow_first_winter" + site) == pytest.approx(normal, rel=1e-3)
        assert v("drain_flow_trip_first_winter" + site) < v("drain_flow_alarm_first_winter" + site) < normal
        assert 1.2 / (1.2 + v("drain_flow_trip_first_winter" + site)) <= v("silica_recovery_limit" + site) + 1e-4
