"""Chapter 24: every formula against a hand calculation or a second route."""
import math

import pytest

from bookdata import read
from ch24 import ch24_supply as S
from ch24 import ch24_tests as T
from steam import saturated, wet


def test_owner_value_supply_enthalpy():
    assert wet(400, read("design", "supply_dryness")).h == pytest.approx(read("design", "supply_enthalpy"), rel=1e-4)


def test_dryness_along_pipe_against_marching():
    a = S.dryness_after(0.99, 28.552, 40, 46.43, 800)
    assert a == pytest.approx(S.dryness_by_marching(0.99, 28.552, 40, 46.43, 800), abs=1e-9)
    assert a == pytest.approx(0.99 - 4111.5 / (46.43 * 2047.3), abs=1e-4)      # by hand


def test_separator_limits_and_mass_balance():
    assert S.separate(0.9, 0.0) == pytest.approx(0.9)
    assert S.separate(0.9, 1.0) == 1.0
    assert S.separate(0.9, 0.95) == pytest.approx(90 / (90 + 0.5))             # 100 kg by hand


def test_window_is_the_inverse_of_throttling():
    x = S.dryness_for_superheat(800, 90.75, 25)
    assert S.superheat(800, x, 90.75) == pytest.approx(25, abs=0.01)
    assert S.superheat(800, 0.95, 90.75) == 0.0


def test_viscosity_against_release_table():
    assert S.viscosity_dilute(433.15 - 273.15) == pytest.approx(14.538324e-6, rel=1e-2)   # table: 1 kg/m3; density neglected here


def test_stokes_droplet_balances_weight():
    s = saturated(p=800)
    d = S.stokes_diameter(0.04, 800)
    weight = math.pi / 6 * d ** 3 * (1 / s.vf - 1 / s.vg) * S.G
    drag = 3 * math.pi * S.viscosity_dilute(s.t) * d * 0.04
    assert weight == pytest.approx(drag, rel=1e-9)


def test_published_dryness_example():
    """SHTM 2010 part 3, A2.6: D = 0.96."""
    assert T.dryness_value(19, 81, 144, 0.632, 0.077) == pytest.approx(0.96, abs=0.006)


def test_dryness_formula_against_enthalpies():
    """The test formula uses one c = 4.18; IF97 enthalpies give the size of that shortcut."""
    mc = T.flask(0.97, 18, 80, 170.4, 0.65)
    assert T.dryness_value(18, 80, 170.4, 0.65, mc) == pytest.approx(0.97, abs=0.005)


def test_henry_against_table_6_of_the_guideline():
    for gas, a, b in (("N2", 2.1716, 2.3509), ("O2", 1.5024, 1.8832), ("CO2", -1.7508, -0.5450)):
        assert math.log(T.henry(gas, 300 - 273.15) / 1e6) == pytest.approx(a, abs=2e-4)
        assert math.log(T.henry(gas, 400 - 273.15) / 1e6) == pytest.approx(b, abs=2e-4)


def test_gas_fraction_and_volume_are_inverse():
    y = T.moles_fraction(3.5, 22, 90.75)
    n = y / (1 - y) * 0.1 / S.M_W
    assert T.gas_volume(n, 22, 90.75) == pytest.approx(3.5)


def test_no_air_left_at_the_boiling_point():
    from steam import t_sat
    assert T.dissolved_air(t_sat(90.75), 90.75) == pytest.approx(0, abs=1e-9)


def test_salt_balance():
    assert S.salt_in_steam(0.99, 0.0, 500) == pytest.approx(5)
    assert S.blowdown(read("design", "feed_water_tds"), 500) == pytest.approx(read("design", "blowdown_fraction"), rel=1e-3)
    b = S.boiler_tds_for(0.1, 0.99, 0.95, S.CL_IN_NACL)
    assert S.salt_in_steam(0.99, 0.95, b) * S.CL_IN_NACL == pytest.approx(0.1)


def test_samples_needed_against_simulation():
    import random
    rnd = random.Random(4)
    n = math.ceil(T.samples_needed(0.05, 0.95))
    hits = sum(any(rnd.random() < 0.05 for _ in range(n)) for _ in range(8000))
    assert hits / 8000 == pytest.approx(0.95, abs=0.01)


def test_slug_on_a_pack_by_hand():
    """Two later evacuations: slug + own condensate - what the pack boils off at 10 kPa."""
    left, own, boiled = S.pack_with_slug(0.251, 4.4, 22, read("design", "exposure_pressure"), 2)
    lat, low = saturated(p=10).hfg, saturated(p=10).t
    t150 = saturated(p=150).t
    first = 22 + 0.7 * (t150 - 22)
    second = low + 0.7 * (t150 - low)
    assert boiled == pytest.approx([4.4 * (first - low) / lat, 4.4 * (second - low) / lat], rel=1e-6)
    assert left == pytest.approx(0.251 + own - sum(boiled), abs=1e-9)
    assert S.pack_with_slug(0.0, 4.4, 22, read("design", "exposure_pressure"), 2)[0] < 0.05


def test_carbon_dioxide_dissolves_again():
    """Henry balance: gas + dissolved = brought; pressure of CO2 follows from its share in the gas."""
    air, n = T.dissolved_air(22, 81.58) * 0.1, 24.0 / 44010 * 0.1
    m = T.gas_left(n, air, 65, 81.58)
    p_co2 = m / (m + air) * (81.58 - 25.04)                                   # p_sat(65 C) = 25.04 kPa
    assert m + p_co2 / T.henry("CO2", 65) * 0.1 / S.M_W == pytest.approx(n, rel=1e-3)
    assert m / n < 0.1


def test_flask_calibration_recovers_the_heat_capacity():
    te = T.flask_calibration(0.65, 80, 20)
    assert T.C_W * 0.65 * (80 - te) / (te - 20) == pytest.approx(T.A_FLASK)
    import random
    rnd, vals = random.Random(1), []
    for _ in range(20000):
        h, c, e = 80 + rnd.gauss(0, .5), 20 + rnd.gauss(0, .2), te + rnd.gauss(0, .5)
        vals.append(T.C_W * 0.65 * (h - e) / (e - c))
    mean = sum(vals) / len(vals)
    sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals))
    assert T.calibration_uncertainty(0.65, 80, 20, .5, .2, .5) == pytest.approx(sd, rel=0.03)


def test_revised_supply_pressure_by_hand():
    """Constant enthalpy: superheat behind the valve = (h1 - hv) / cp, with cp 2.25 kJ/(kg K) near saturation."""
    h, p2 = 2765.5, read("revised_steam", "sterilizer_supply_pressure")
    assert S.superheat(800, 0.9986, p2) == pytest.approx((h - saturated(p=p2).hg) / 2.25, abs=0.3)
    assert S.superheat(800, 0.9986, p2) > S.superheat(800, 0.9986, 400)
    limit = read("design", "chamber_design_pressure") * 1000    # kPa gauge
    for site in ("atmospheric_pressure", "atmospheric_pressure_kabul"):
        assert p2 - read("design", site) < limit < 400 - read("design", site)
