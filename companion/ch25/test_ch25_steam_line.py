"""Chapter 25: each relation against a hand value, another route or an opened source."""
import math

import pytest

import ch25_day as day
import ch25_results as r
import ch25_steam_line as c
from bookdata import read
from steam import saturated

D = lambda k: read("design", k)


def test_viscosity_points_of_the_release():          # IAPWS R12-08, table 4
    assert c.viscosity(160.0, 1.0) * 1e6 == pytest.approx(14.538324, rel=1e-6)
    assert c.viscosity(600.0, 100.0) * 1e6 == pytest.approx(35.802262, rel=1e-6)


@pytest.mark.parametrize("name,flow,length", [("main", r.QM, r.LM), ("branch", r.QB, r.LB)])
def test_project_numbers(name, flow, length):
    s = saturated(p=r.P1)
    d = 0.0225
    assert c.pipe_state(flow, d, r.P1)[0] == pytest.approx(D(f"steam_{name}_velocity"), rel=1e-3)
    assert c.darcy_drop(flow, d, length, r.P1) == pytest.approx(D(f"steam_{name}_pressure_drop"), rel=1e-3)
    assert c.heat_loss(0.0267, r.INS, s.t, r.ROOM, r.KI, r.HO) == pytest.approx(D(f"steam_{name}_heat_loss_per_metre"), rel=1e-3)
    fits = [dn for dn, di in c.INSIDE.items() if c.pipe_state(flow, di / 1000, r.P1)[0] <= D("steam_velocity_limit")]
    assert fits[0] == D(f"steam_{name}_nominal_size")


def test_inside_diameters_of_the_table():
    for dn, (do, w) in c.PIPES.items():
        assert do - 2 * w == pytest.approx(c.INSIDE[dn], abs=0.09)


def test_drop_two_routes():
    """Closed form (P v constant) against small steps with steam tables and an energy balance."""
    for flow in (147.99, 289.4):
        assert 800 - c.outlet(flow, 0.0225, 40, 800) == pytest.approx(800 - c.outlet_steps(flow, 0.0225, 40, 800, n=300)[0], rel=0.02)


def test_small_drop_is_darcy_and_choking_exists():
    assert 800 - c.outlet(10, 0.0225, 1, 800) == pytest.approx(c.darcy_drop(10, 0.0225, 1, 800), rel=1e-3)
    q, pe = c.most(0.0225, 40, 800)
    assert c.outlet(q * 0.999, 0.0225, 40, 800) and c.outlet(q * 1.001, 0.0225, 40, 800) is None
    B = 800e3 * saturated(p=800).vg                       # velocity at the end = sqrt(B)
    assert c.flux(q, 0.0225) * B / (pe * 1000) == pytest.approx(math.sqrt(B), rel=1e-6)


def test_nozzle_three_routes():
    s = saturated(p=730)
    steam = c.nozzle(730, 100)[0]
    assert steam == pytest.approx(c.nozzle_power(730, s.vg, 0.1, c.exponent(730)), rel=2e-3)
    assert steam == pytest.approx(51.5 / 3600 * 0.45359237 / 0.0254 ** 2 / 6894.757 * 730e3, rel=5e-3)
    assert c.nozzle(730, 400)[0] == pytest.approx(c.nozzle(730, 50)[0], rel=1e-6)          # choked
    assert c.critical_ratio(1.4) == pytest.approx(0.528, abs=5e-4)


def test_dryness_hand_against_steps():
    w = c.heat_loss(0.0267, r.INS, saturated(p=800).t, r.ROOM, r.KI, r.HO)
    for flow in (6.564, 147.99):
        assert r.dryness(flow, w, 0.0225) == pytest.approx(c.outlet_steps(flow, 0.0225, 40, 800, 0.99, w, 300)[1], abs=5e-4)


def test_guided_cantilever_by_integration():
    """Beam built in at both ends, one end displaced: E I y'' = F (L/2 - x)."""
    L, F, EI, n = 3.5, 43.0, 2473.0, 20000
    y = slope = 0.0
    for i in range(n):
        x = (i + 0.5) * L / n
        slope += F * (L / 2 - x) / EI * L / n
        y += slope * L / n
    assert abs(slope) < 1e-6
    assert y == pytest.approx(F * L ** 3 / 12 / EI, rel=1e-3)
    assert 0.0267 / 2 * F * L / 2 / EI == pytest.approx(3 * 0.0267 * y / L ** 2 , rel=1e-3)   # strain


def test_warm_up_close_to_owner():
    m = c.pipe_mass("DN20") * r.LM * D("steel_heat_capacity") * (saturated(p=800).t - r.ROOM) / saturated(p=800).hfg
    assert m == pytest.approx(D("steam_main_warm_up_condensate"), rel=0.01)


def test_largest_flow_without_pv_constant():
    """P v = const against steam tables with the energy balance: the limit stands within 3 percent."""
    assert c.most_steps(0.0225, 40, 800) == pytest.approx(c.most(0.0225, 40, 800)[0], rel=0.03)


def test_design_day_in_half_minutes():
    q = day.day_flow()
    assert max(q) == pytest.approx(read("ch20", "steam_peak_instant_design_day"), rel=1e-3)
    assert max((a + b) / 2 for a, b in zip(q[::2], q[1::2])) == pytest.approx(D("steam_main_flow"), rel=1e-3)
    assert (sum(q) / 120 + 17 * D("steam_line_condensate")) == pytest.approx(D("steam_design_day"), rel=2e-3)


def test_generator_pressure_against_hand_estimate():
    """At a constant 200 kg/h three generators at full power lose hot-water enthalpy at a known rate."""
    p = day.generator_pressure([200.0] * 4, 3)[-1]
    short = (200 + D("steam_line_condensate") - 3 * D("generator_capacity")) * 2 / 60
    fall = short * D("generator_heat_per_kg") / (3 * D("generator_water_content"))
    assert saturated(p=800).hf - saturated(p=p).hf == pytest.approx(fall, rel=0.25)          # the heater needs time to open
    assert saturated(p=800).hf - saturated(p=p).hf > fall
    assert day.generator_pressure([0.0] * 60, 3)[-1] == pytest.approx(796, abs=5)


def test_fittings_cost_what_the_hand_formula_says():
    a = day.before_valve(r.QM, "DN20", "DN20", 800)[1]
    b = day.before_valve(r.QM, "DN20", "DN20", 800, extra_k=1)[1]
    assert a - b == pytest.approx(c.flux(r.QB, 0.0225) ** 2 * saturated(p=735).vg / 2000, rel=0.02)


def test_revised_line_agrees_with_the_revised_design():
    """DN25 with 208 kg/h: the pressure of this chapter's printed generator pressure against the published value."""
    from ch25_day import before_valve
    flow, one = read("revised_steam", "steam_peak_instant_machines"), read("revised_steam", "steam_admission_masses")[0] * 40
    got = before_valve(flow, "DN25", "DN25", 734.3, one=one + read("design", "jacket_steam_flow"))[1]
    assert abs(got - read("revised_steam", "lowest_pressure_before_valve")) < 0.5
    assert got > read("revised_steam", "pressure_needed_before_valve")


def test_one_revised_pulse_against_an_energy_balance():
    """Starts 17 min apart: the generators lose the hot-water enthalpy of the shortage of one 1.5 min pulse."""
    flow = read("revised_steam", "steam_admission_masses")[0] * 40 + 5 * read("design", "jacket_steam_flow")
    p = r.revised_generator(17)
    short = (flow + D("steam_line_condensate") - 3 * D("generator_capacity")) * 1.5 / 60
    fall = short * D("generator_heat_per_kg") / (3 * D("generator_water_content"))
    assert saturated(p=800).hf - saturated(p=p).hf > fall
    got = day.before_valve(flow, "DN25", "DN25", p, one=flow - 4 * read("design", "jacket_steam_flow"))[1]
    assert 729.1 < got < day.before_valve(flow, "DN25", "DN25", 800)[1]
