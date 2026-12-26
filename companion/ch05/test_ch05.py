"""Chapter 5: every formula against a hand calculation, a table of the source or a second route."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import pytest  # noqa: E402
import ch05_steady as st  # noqa: E402
import ch05_film as fi  # noqa: E402
import ch05_transient as tr  # noqa: E402
import ch05_warmup as wu  # noqa: E402


def test_stefan_boltzmann_from_exact_constants():
    k, h, c = 1.380649e-23, 6.62607015e-34, 299792458
    assert 2 * math.pi**5 * k**4 / (15 * h**3 * c**2) == pytest.approx(st.SIGMA, rel=1e-9)


def test_cylinder_resistance_by_thin_shells():
    n, r1, r2, k = 4000, .017, .047, .045
    dr = (r2 - r1) / n
    shells = sum(dr / (k * 2 * math.pi * (r1 + (i + .5) * dr)) for i in range(n))
    assert shells == pytest.approx(math.log(r2 / r1) / (2 * math.pi * k), rel=1e-6)


def test_critical_radius_is_the_maximum_loss():
    k, h, r1 = .045, 8.0, .003
    loss = lambda r: 1 / (math.log(r / r1) / k + 1 / (h * r))                    # noqa: E731
    best = max((r1 + i * 1e-6 for i in range(20000)), key=loss)
    assert best == pytest.approx(k / h, abs=2e-6)


def test_radiation_coefficient_is_the_difference_of_fourth_powers():
    h = st.radiation(134, 20, .12)
    assert h * 114 == pytest.approx(.12 * st.SIGMA * (407.15**4 - 293.15**4), rel=1e-12)


def test_free_convection_against_the_worked_example_of_the_source():
    """Lienhard Example 8.4 has another g; here a hand value at 40 C, 0.6 m."""
    h, ra = st.free_convection(40, 20, .6)
    beta, nu, pr, k = 1 / 303.15, 1.6e-5, .707, .02662
    ra2 = 9.80665 * beta * 20 * .216 * pr / nu**2
    assert ra == pytest.approx(ra2, rel=.01)
    f = (1 + (.559 / pr) ** .5625) ** (4 / 9)
    assert h == pytest.approx((.36 + .518 * ra2**.25 / f) * k / .6, rel=.01)


def test_film_against_the_worked_example_of_the_source():
    """Lienhard Example 8.6: 0.3 m strip at 90 C, steam 100 C: 0.104 mm, 86.8 kW/m2."""
    delta, _, hm = fi.film(100, 90, .3)
    assert 1000 * delta == pytest.approx(.104, abs=.001)
    assert hm * 10 == pytest.approx(8.68e4, rel=.01)


def test_film_by_integrating_the_balance_downwards():
    delta, _, hm = fi.film(134, 124, .15)
    s = fi.saturated(t=134)
    k, nu = (fi.interp(st.WATER, 129 + 273.15, c) for c in ("k", "nu"))
    rho = 1 / fi.liquid(s.p, 129).v
    n, gam, heat = 20000, 0.0, 0.0                 # gam: condensate per width, kg/(m s)
    for _ in range(n):
        d = max((3 * nu * gam / (9.80665 * (rho - 1 / s.vg))) ** (1 / 3), 5e-6)
        q = k * 10 / d
        gam += q / (s.hfg * 1000) * .15 / n
        heat += q / n
    assert d == pytest.approx(delta, rel=.002)
    assert heat / 10 == pytest.approx(hm, rel=.01)


def test_roots_against_the_table_of_the_source():
    """Lienhard Table 5.2."""
    for shape, bi, lam, amp in (("cylinder", 1, 1.25578, 1.2071), ("slab", 1, .86033, 1.1191),
                                ("cylinder", .1, .44168, 1.0246), ("slab", .1, .31105, 1.0161),
                                ("cylinder", 100, 2.38090, 1.6015), ("slab", 100, 1.55525, 1.2731)):
        x, a = tr.first_root(shape, bi)
        assert x == pytest.approx(lam, abs=1.5e-5) and a == pytest.approx(amp, abs=1e-4)


def test_rings_and_series_agree():
    th = 1 / 114
    t = tr.centre_time("cylinder", tr.STEEL, tr.R, tr.HS, th)
    num = tr.reach(tr.rod_history(tr.STEEL, tr.R, lambda d: tr.HS, 1.2 * t, n=20), tr.NEAR)
    assert num == pytest.approx(t, rel=.005)


def test_rings_in_weak_heating_follow_one_temperature():
    tau = tr.STEEL[1] * tr.STEEL[2] * .03 / 40
    h = tr.rod_history(tr.STEEL, tr.R, lambda d: 10.0, 600, n=8)
    t, centre, _ = h[-1]
    assert centre == pytest.approx(134 - 114 * math.exp(-t / tau), abs=.35)


def test_bare_chamber_loss_lies_near_the_flux_of_the_wall_table():
    """Flux of a bare wall at 133 C (558 and 1469 W/m2) times the area, at 134 C a little more."""
    for eps, flux in ((.12, 558), (.93, 1469)):
        loss = st.outside(134, 20, .512, eps) * wu.bare_area() * 114
        assert loss == pytest.approx(flux * wu.bare_area(), rel=.02)


def test_bare_cooling_with_small_and_large_steps():
    a = wu.bare_run(56400.0, .93, 0, 134, 3600, dt=1.0)[1]
    assert a == pytest.approx(wu.bare_run(56400.0, .93, 0, 134, 3600, dt=5.0)[1], abs=.1)


def test_tank_holds_its_water():
    assert math.pi * .16 * 1.05 > 500 * wu.liquid(200, 80).v


def test_warm_up_two_routes():
    c, ua = 65800.0, 1.741
    exact, kg = wu.warm_up(c, ua, 30 / 3600, 2.162e6, 20, 134, 20)
    assert wu.stepped(c, ua, 30 / 3600, 2.162e6, 20, 134, 20) == pytest.approx(exact, rel=1e-3)
    assert kg == pytest.approx(c * 114 / 2.162e6, rel=.01)
