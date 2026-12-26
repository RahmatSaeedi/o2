import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import appA_math as m  # noqa: E402
import appA_units as u  # noqa: E402

# NIST SP 811 Appendix B.9 (opened 2026-12-25), to its printed digits
SP811 = {"psi": 6.894757e3, "kgf/cm2": 9.80665e4, "mmHg": 1.333224e2, "inHg": 3.386389e3,
         "inH2O": 2.490889e2, "gpm(US)": 3.785412e-3 / 60, "Btu": 1.055056e3,
         "Btu/h": 2.930711e-1, "hp": 7.456999e2, "hp(metric)": 7.354988e2, "mbar": 1e2,
         "ton_refrig": 3.516853e3,
         "cfm": 2.831685e-2 / 60, "lb/h": 4.535924e-1 / 3600}


@pytest.mark.parametrize("name", SP811)
def test_factors_against_sp811(name):
    assert u.FACTORS[name] == pytest.approx(SP811[name], rel=4e-7)


def test_hand_conversions():
    assert u.convert(1, "m3/h", "L/min") == pytest.approx(1000 / 60)
    assert u.celsius(212) == pytest.approx(100) and u.celsius(-40) == pytest.approx(-40)
    assert u.FACTORS["gfd"] / u.FACTORS["L/(m2 h)"] == pytest.approx(3.785412 / .09290304 / 24, rel=1e-6)
    assert u.pump(150, 10) == pytest.approx(1034.2136e3 * 6.30902e-4, rel=1e-5)
    assert u.kv_of_cv() == pytest.approx(.2271247 / math.sqrt(.06894757), rel=1e-6)


def test_trapezoid():
    assert m.trapezoid([0, 1, 3], [0, 2, 6]) == pytest.approx(9)          # exact for a line
    e = [abs(m.trapezoid(x, [v * v for v in x]) - 1 / 3) for x in ([0, .5, 1], [0, .25, .5, .75, 1])]
    assert e[0] == pytest.approx(1 / 24) and e[0] / e[1] == pytest.approx(4)


def test_first_order():
    h = 1e-5
    d = (m.first_order(3 + h, 400, 50, 4) - m.first_order(3 - h, 400, 50, 4)) / 2 / h
    assert d == pytest.approx((50 - m.first_order(3, 400, 50, 4)) / 4, rel=1e-6)
    assert m.euler(400, 50, 4, 1, 4)[4] == pytest.approx(50 + 350 * .75 ** 4)
    fine = m.euler(400, 50, 4, .001, 4000)[-1]
    assert fine == pytest.approx(m.first_order(4, 400, 50, 4), rel=1e-4)


def test_interpolation_and_blend():
    assert m.linear(25, 20, 30, 400, 800) == 600
    assert m.loglinear(25, 20, 30, 400, 800) == pytest.approx(math.sqrt(400 * 800))
    a, b = m.solve2(1, 1, 1.2, 500, 20, 120)
    assert (a, b) == (pytest.approx(.2), pytest.approx(1.0))
    with pytest.raises(ValueError):
        m.solve2(1, 1, 1, 2, 2, 2)


def test_tank_three_methods_and_quadrature():
    a = m.newton(.25, 2)[-1]
    assert m.bisect(.25, 0, 2 * math.pi, 1e-9)[0] == pytest.approx(a, abs=1e-8)
    assert m.fixed_point(.25, 2, 80)[-1] == pytest.approx(a, abs=1e-8)
    # independent: add horizontal strips of a circle of diameter 1 up to the depth
    h, n = m.depth(a), 20000
    area = sum(2 * math.sqrt(z * (1 - z)) * h / n for z in ((i + .5) * h / n for i in range(n)))
    assert area / (math.pi / 4) == pytest.approx(.25, abs=1e-5)
    assert m.depth(m.newton(.5, 2)[-1]) == pytest.approx(.5)


def test_line():
    b0, b1, s, _ = m.line_fit([0, 1, 2], [1, 3, 5])
    assert (b0, b1) == (pytest.approx(1), pytest.approx(2)) and s < 1e-12
    b0, b1, _, _ = m.line_fit(m.CAL_X, m.CAL_Y)

    def sq(p, q):
        return sum((y - p - q * x) ** 2 for x, y in zip(m.CAL_X, m.CAL_Y))
    assert all(sq(b0 + i, b1 + j) > sq(b0, b1) for i, j in ((.01, 0), (-.01, 0), (0, 1e-4), (0, -1e-4)))


def test_probability_and_uncertainty():
    assert m.at_least_one(.1) == pytest.approx(1 - (1 - .1 / 1e6) ** 1e6, rel=1e-5)
    law, mc = m.pump_uncertainty(.02, .03, 652)
    assert law == pytest.approx(mc, rel=.01)


def test_examples():
    import appA_examples as x
    assert x.two_of_three(.04) == pytest.approx(.884736 + .110592)
    assert x.two_of_three(0) == 1 and x.two_of_three(1) == 0
    assert m.line_fit([0, 1, 2, 3], [6.0, 5.1, 3.9, 3.0])[1] == pytest.approx(-5.1 / 5)


def test_spread_normal_poisson():
    import statistics
    x = [10.1, 9.8, 10.3, 10.0, 9.9, 10.5]
    assert m.spread(x)[:2] == (pytest.approx(statistics.mean(x)), pytest.approx(statistics.stdev(x)))
    n = 4000                                     # area of the curve by trapezoids
    z = [-1 + 2 * i / n for i in range(n + 1)]
    area = m.trapezoid(z, [math.exp(-v * v / 2) / math.sqrt(2 * math.pi) for v in z])
    assert m.inside(1) == pytest.approx(area, abs=1e-6)
    assert sum(m.poisson(j, 2) for j in range(40)) == pytest.approx(1)
    k, p = 100000, 2 / 100000
    assert m.poisson(2, 2) == pytest.approx(math.comb(k, 2) * p ** 2 * (1 - p) ** (k - 2), rel=1e-4)
