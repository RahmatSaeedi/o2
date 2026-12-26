"""Chapter 27: hand values, second routes and the project numbers this chapter owns."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch27_pretreatment as P  # noqa: E402

OWNED = {"to_ro": "softened_water_to_ro_design_day", "process": "softened_water_process_design_day",
         "soft": "softened_water_design_day", "load": "hardness_load_design_day",
         "regenerations": "softener_regenerations_design_day", "salt": "softener_salt_design_day",
         "brine": "softener_waste_design_day", "filter_flow": "filter_design_flow",
         "backwash": "filter_backwash_design_day", "contact": "carbon_contact_time_real",
         "raw": "raw_water_design_day"}


@pytest.mark.parametrize("site", ["", "_kabul"])
def test_project_numbers_within_a_tenth_of_a_per_cent(site):
    p = P.plant(site)
    for mine, key in OWNED.items():
        if site and mine == "filter_flow":
            continue                                   # Herat equipment; Kabul flow is printed in the text
        assert math.isclose(p[mine], P.design(key, site), rel_tol=1e-3), key
    s = P.softened(P.raw_water(site), 5 / P.design("raw_hardness", site))
    assert math.isclose(sum(s.values()) + P.design("raw_silica", site), P.design("softened_tds", site), rel_tol=1e-3)


def test_sizes():
    d = P.design
    assert d("softener_resin_volume") == math.ceil(d("hardness_load_design_day") * 1000 / 50 / 50) * 50
    assert math.isclose(d("carbon_volume_total"), math.ceil(d("first_pass_feed_flow") * 1000 / 6 / 10) * 10)
    need = math.sqrt(4 * d("filter_design_flow") / 10 / math.pi)
    assert need < d("filter_diameter") < need + 0.05


def test_bed_by_hand():
    # viscous term only: 150 x 1e-3 x 0.58^2 x 1e-3 / (0.42^3 x 25e-8) = 2.724 kPa/m; inertia 27.4 Pa/m
    assert math.isclose(P.bed_gradient(1e-3, .5e-3, .42, 1000, 1e-3), 2724.3 + 27.4, rel_tol=1e-3)
    u = P.fluidisation_velocity(.45e-3, 1650, .42, 1000, 1e-3)
    assert math.isclose(P.bed_gradient(u, .45e-3, .42, 1000, 1e-3), .58 * 1650 * P.G, rel_tol=1e-9)
    eps = P.fluidised_porosity(3 * u, .45e-3, 1650, 1000, 1e-3, .42)
    assert math.isclose(P.bed_gradient(3 * u, .45e-3, eps, 1000, 1e-3), (1 - eps) * 1650 * P.G, rel_tol=1e-6)
    assert P.fluidised_porosity(.9 * u, .45e-3, 1650, 1000, 1e-3, .42) == .42


def test_resin_drop_against_the_makers_chart():
    # Purolite figure 20, 10 C, 20 m/h: read as about 30 kPa/m; the grain size is an estimate
    rho, mu = P.water(10)
    assert 18 < P.bed_gradient(20 / 3600, .65e-3, .37, rho, mu) / 1000 < 40


def test_expansion_by_a_second_route():
    """Richardson-Zaki must also show both layers open at 35 m/h, and less than Ergun does."""
    for t in (10, 26):
        rho, mu = P.water(t)
        for g, d, e in ((.45e-3, 1650, .42), (.75e-3, 500, .50)):
            a = P.expansion(P.porosity_richardson_zaki(35 / 3600, g, d, rho, mu, e), e)
            assert 0.1 < a < P.expansion(P.fluidised_porosity(35 / 3600, g, d, rho, mu, e), e)
    assert math.isclose(P.terminal_velocity(20e-6, 1650, 1000, 1e-3), 1650 * P.G * 4e-10 / .018, rel_tol=.01)   # Stokes


def test_exchange_equilibrium():
    for x, c in ((.49, .0109), (.2, 1.83), (.01, .0109)):
        y = P.resin_calcium(x, c)
        assert math.isclose(y / (1 - y) ** 2, P.selectivity() * 2 / c * x / (1 - x) ** 2, rel_tol=1e-9)
    assert P.resin_calcium(0, .01) == 0


def test_run_by_stepping():
    """Fill the resin litre of water by litre of water instead of dividing."""
    left, v = 50 * 300.0, 0.0
    while left > 0:
        left -= .01 * 268.38
        v += .01
    assert math.isclose(v, P.run_volume(50, 300, 268.38), rel_tol=1e-3)


def test_carbon_by_slices():
    c, k = 1.0, .01
    for _ in range(20000):
        c -= k * c * 300 / 20000
    assert math.isclose(c, P.remaining(k, 5), rel_tol=1e-3)
    assert math.isclose(P.remaining(P.rate_needed(2, .1, 7), 7), .05)
    assert math.isclose(P.remaining(k, 5) ** 2, P.remaining(k, 10))


def test_published_rate_constants():
    flow = .040 / 3600 / .096e-3                       # 40 L/h through 96 mL
    assert math.isclose(flow * math.log(4.5 / 1.07), .166, abs_tol=.001)
    assert math.isclose(flow * math.log(4.5 / .09), .451, abs_tol=.003)
    assert math.isclose(flow * math.log(4.5 / 1.62), .119, abs_tol=.001)
    assert flow * math.log(4.5 / 2.8) < .06           # the source prints 0.084 in this row


def test_stoichiometry():
    assert math.isclose(P.smbs_ratio(), 1.34, abs_tol=.002)          # maker's manual
    assert math.isclose(P.salt_min(), 1.168, abs_tol=.001)


def test_bypass_and_index():
    assert math.isclose(P.bypass(.02, 268.38, 5), 10.27, abs_tol=.01)
    for s in ("", "_kabul"):
        assert abs(P.concentrate_index(s) - P.concentrate_langelier(s)) < .15
    assert P.concentrate_index("", 5) < 0 < P.concentrate_index("", 10)
    # the returned second-pass concentrate acts like three logarithms less, within the change of activity
    drop = P.concentrate_index("") - P.concentrate_index("", second_pass=True)
    assert math.isclose(drop, -3 * math.log10(1 - P.return_flow() / P.design("first_pass_feed_flow")), abs_tol=.06)
