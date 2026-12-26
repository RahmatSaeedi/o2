import math

from bookdata import read
from ch21 import ch21_lines as L
from ch21 import ch21_pump as Q


def test_owner_values_reproduced():
    for pa, key in ((Q.P_ATM, "vacuum_pump_capacity_needed"), (Q.P_ATM_K, "vacuum_pump_capacity_needed_kabul")):
        assert math.isclose(Q.flow_needed(Q.V, Q.T_EV, pa, Q.P_LOW), read("design", key), rel_tol=1e-3)


def test_pumpdown_against_small_steps():
    for pu, r in ((0, 0), (6.6, 0), (3.3, .13)):
        assert math.isclose(Q.pumpdown_time(Q.V, 1, 90, 10, pu, r), Q.by_steps(Q.V, 1, 90, 10, pu, r), rel_tol=2e-3)
    assert Q.pumpdown_time(Q.V, 1, 90, 10, 6.6, 5) == math.inf


def test_flow_and_time_are_inverse():
    s = Q.flow_needed(Q.V, 2.5, 90, 10, 5)
    assert math.isclose(Q.pumpdown_time(Q.V, s / 60, 90, 10, 5), 2.5)


def test_hyperbola_against_published_curve():
    for p, s, _ in Q.catalogue():
        if 4 <= p <= 40:
            assert abs(s - Q.S_FIT * (1 - Q.PU_15 / p)) < 1.1          # reading error
    a, b = Q.pumpdown_time(Q.V, Q.S_FIT / 60, 90, 10, Q.PU_15), Q.by_catalogue(Q.V, 90, 10)
    assert abs(a / b - 1) < .02


def test_water_of_the_pump_by_hand():
    out = Q.outlet_temperature(26)
    assert math.isclose(out, 26 + 180 / (5 * 4.186))
    # 5 parts of fresh water and 3 parts that come back make the 8 parts that enter
    assert math.isclose(Q.inlet_temperature(26), (5 * 26 + 3 * out) / 8)
    assert Q.inlet_temperature(26, 8) == Q.inlet_temperature(26, 20) == 26
    assert math.isclose(Q.lowest_pressure(15), Q.PU_15)


def test_mixing_formula_against_the_table_of_the_maker():
    """The heat behind the make-up table must be the shaft power of the curve at 12 kPa."""
    power = 1.89 + (2.02 - 1.89) * 2 / 5
    for dt, mu in Q.MAKE_UP:
        w = dt * mu * 1000 / 3600 * Q.CP / (1 - mu / 0.48)
        assert abs(w / power - 1) < .06


def test_strict_estimate_returns_the_test_of_the_maker():
    assert math.isclose(Q.lowest_pressure_strict(Q.outlet_temperature(15, Q.TOTAL_60, 1.89)), Q.PU_15)
    assert Q.lowest_pressure_strict(Q.outlet_temperature(26)) > Q.lowest_pressure(Q.inlet_temperature(26))


def test_condenser_steps_lie_below_the_end_state():
    kg = L.KEEP * L.condensed(L.PULSES[0], 150)
    end = L.vapour(150, L.condensed(L.PULSES[0], 150))[1] * L.water_per_kg(2584, 40.8, 26)
    assert L.condenser_water(kg, False) < L.condenser_water(kg, True) < end
    assert math.isclose(L.condenser_water(kg, True, n=500), L.condenser_water(kg, True), rel_tol=1e-3)


def test_isothermal_power_has_its_maximum_at_p_over_e():
    best = max(range(100, 900), key=lambda i: Q.isothermal_power(60, i / 10, 90.75))
    assert abs(best / 10 - 90.75 / math.e) < .1


def test_choke_factor_is_the_maximum_of_the_flux():
    """Second route: search the largest rho u of an isentropic expansion."""
    for g in (1.3, 1.4):
        def flux(x):                                # in units of P0 / sqrt(R T0)
            return x ** (1 / g) * math.sqrt(2 * g / (g - 1) * (1 - x ** ((g - 1) / g)))
        x = max((i / 10000 for i in range(3000, 9999)), key=flux)
        assert math.isclose(flux(x), L.choke(g), rel_tol=1e-6)
        assert abs(x - L.critical_ratio(g)) < 2e-4


def test_mixing_returns_the_limit():
    m = L.water_per_kg(2670, 60, 26)
    assert math.isclose(L.mixture_temperature(m, 26, 1, 2670), 60)


def test_leak_hole_gives_back_the_rise():
    m, d = L.leak_hole(.13)
    a = math.pi / 4 * (d / 1000) ** 2
    assert math.isclose(a * L.choked_flux(Q.P_ATM, 22, L.R_AIR, 1.4), m)
    assert .3 < d < .45


def test_condensed_mass_adds_up():
    total = sum(L.PULSES) + L.HEAT
    cond = sum(L.condensed(m, p) for m, p in zip(list(L.PULSES) + [L.HEAT], [150] * 3 + [Q.P_EXP]))
    assert math.isclose(cond, read("design", "chamber_condensate_per_cycle"), rel_tol=1e-3)
    assert math.isclose(total - cond, read("design", "steam_fill_mass"), rel_tol=1e-3)


def test_design_power_and_drain_values():
    assert read("design", "vacuum_pump_power") == Q.POWER and read("design", "drain_temperature_limit") == 60


def test_revised_values_agree_with_this_chapter():
    r = lambda key: read("revised_steam", key)                                             # noqa: E731
    assert math.isclose(r("vacuum_pump_time_per_cycle"), read("design", "vacuum_pump_time_per_cycle") + Q.T_EV)
    assert math.isclose(r("seal_water_per_cycle"), r("vacuum_pump_time_per_cycle") * Q.FRESH)
    p = r("sterilizer_supply_pressure")
    area = L.PULSES[0] / 90 / L.choked_flux(p, Q.t_sat(p), L.R_ST, 1.3) * 1e6 / .8         # 0.8 as in chapter 25
    assert abs(area / r("inlet_valve_opening") - 1) < .02
