"""Chapter 31: the project numbers, and every closed formula against a second route."""
import math
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch31_loop as L  # noqa: E402
import ch31_quality as Q  # noqa: E402

D = L.D


def near(a, b, r=1e-3):
    assert a == pytest.approx(b, rel=r)


def test_loop_reproduces_the_project():
    back, sup, u = L.supply(D("dialysis_station_flow_total"), D("loop_minimum_velocity"), D("dialysis_loop_inside_diameter"))
    near(back, D("dialysis_loop_return_flow"))
    near(sup, D("dialysis_loop_flow"))
    near(u, D("dialysis_loop_velocity"))
    dp = L.friction(sup, D("dialysis_loop_length"), 22.1)[0]
    near(dp, D("dialysis_loop_friction"))
    near((dp + 200) * 1000 / 998 / L.G, D("dialysis_loop_pump_head"))
    assert L.supply(0.72, 0.6, 16.0)[2] > 1.5            # the smaller tube is refused


def test_second_pass_reproduces_the_project():
    back = D("dialysis_loop_pump_head") * 998 * L.G / 1e6
    w = L.second_pass(1.55, .85, D("first_pass_permeate_tds"), 26, back)
    c = L.second_pass(1.55, .85, D("first_pass_permeate_tds_winter"), 15, back)
    near(w["tds"], D("second_pass_permeate_tds"))
    near(w["concentrate_tds"], D("second_pass_concentrate_tds"))
    near(c["pressure"], D("second_pass_feed_pressure_winter"))
    near(c["recycle"], D("second_pass_recycle_flow"))
    near(c["feed"] / 3.6 * c["pressure"] / .5, D("second_pass_pump_power"))
    near(w["fresh"] * D("first_pass_permeate_tds"), 1.55 * w["tds"] + w["waste"] * w["concentrate_tds"], 1e-4)   # salt balance
    near(24 * 0 + sum(D("second_pass_run_profile")) * c["waste"], D("second_pass_concentrate_design_day"))


def test_profile_ends_at_least_velocity():
    rows = L.profile(L.supply(.72, .6, 22.1)[1], .03)
    near(rows[-1][2], .6)
    near(rows[-1][3], 200)
    fine = sum((b[0] - a[0]) / 200 / a[2] for a, b in zip(rows[::2], rows[1::2]) for _ in range(200))
    near(L.travel(rows, 160), fine)


def test_carbon_by_slices():
    c, n = .5, 20000
    for _ in range(n):
        c -= .3 * c * 10 / n
    near(c, Q.after_bed(.5, .3, 10), 1e-3)
    c1 = Q.after_bed(.5, .3, 5)
    near(Q.after_bed(c1, .3, 5), c1 ** 2 / .5)


def test_tank_by_steps():
    tau, c, dt = 6.68, 0.0, .0005
    for _ in range(int(5 / dt)):
        c += (.5 - c) / tau * dt
    near(c, Q.tank(0, .5, tau, 5))
    near(Q.tank(0, .5, tau, Q.time_to(0, .5, tau, .1)), .1)


def test_co2_charge_balance():
    h, _ = Q.co2_conductivity(12.4)
    near(h * h / (12.4 / 44010 - h), Q.K1)


def test_charge_balance_with_bicarbonate():
    for salt in (1.5213, 2.846, 28.014):
        b, h, _ = Q.gas_part(salt, 12.371)
        near(h * (b + h) / (12.371 / 44010 - h), Q.K1)
    near(Q.gas_part(0, 12.371)[1], Q.co2_conductivity(12.371)[0])         # no salt: the simple limit
    b, h, _ = Q.gas_part(28.014, 12.371)                                   # the pH formula of chapter 28
    assert -math.log10(h) == pytest.approx(6.35 + math.log10(b / (12.371 / 44010)), abs=.01)
    parts = Q.ion_parts()                                                  # the ions carry equal charge
    plus = sum(Q.MORE[k][1] * parts[k][1] for k in ("sodium", "potassium", "calcium", "magnesium"))
    minus = sum(Q.MORE[k][1] * parts[k][1] for k in ("bicarbonate", "sulfate", "chloride", "nitrate", "fluoride"))
    near(plus, minus, 5e-3)


def test_tank_with_hourly_level():
    over, peak, back = Q.hourly(1.0086)
    assert over == pytest.approx(1.88, abs=.02) and peak == pytest.approx(.224, abs=.01) and 5.5 < back < 7


def test_side_tube_reaches_the_steady_value():
    near(L.fin_after(.1, 0.0, 82, 40000), L.fin(.1, 0.0, 82)[1], 2e-3)
    assert L.fin_after(.1, 0.02, 82, 600) < 25


def test_zero_colonies_by_trials():
    random.seed(1)
    # 3 per mL, 1 mL drawn from a bottle of 1000 mL: how often is the plate empty?
    empty = sum(all(random.random() > .001 for _ in range(3000)) for _ in range(3000)) / 3000
    assert empty == pytest.approx(.05, abs=.012)


def test_hot_loop_by_marching():
    h = L.hot_loop(.02)
    t, n = L.HOT, 5000
    for _ in range(n):
        t -= h["u"] * (t - L.AIR) * 160 / n / h["mcp"]
    near(t, h["end"], 1e-4)
    t, s = L.START, 0
    while t < L.HOT:
        t += (L.HEATER - h["ul"] / 1000 * (t - L.AIR)) / h["capacity"]
        s += 1
    near(s, h["time"], 2e-3)


def test_fin_by_differences():
    m, end = L.fin(.1, 0.0, 82)
    n = 400
    dx = .1 / n
    # shoot from the closed end: gradient zero there, march back to the base
    th, g = 1.0, 0.0
    for _ in range(n):
        g += m * m * th * dx
        th += g * dx
    near((82 - L.AIR) / th, end - L.AIR, 1e-2)


def test_a0():
    near(L.a0_rate(90) * 60, 600)
    near(L.a0_rate(70) * 6000, 600)


def test_revised_values_printed_in_the_text():
    r = lambda key: Q.read("revised_water", key)  # noqa: E731
    near(Q.contact(r("carbon_volume_total"), 2 * D("first_pass_feed_flow")), 5.95)
    near(Q.contact(r("carbon_volume_total"), D("first_pass_permeate_flow") / r("recovery_second_pass_off")), 10.2)
    waste = D("second_pass_feed_flow") - D("second_pass_permeate_flow")
    near((24 - r("permeate_design_day") / 1.2) * waste, r("second_pass_concentrate_drained"))
    near(r("second_pass_concentrate_returned") + r("second_pass_concentrate_drained"), 24 * waste)
    assert r("second_pass_run_hours") == 24
