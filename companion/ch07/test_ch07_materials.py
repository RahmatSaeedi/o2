"""Chapter 7: every relation against a hand calculation or a second route."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch07_corrosion as cor  # noqa: E402
import ch07_fe as fe  # noqa: E402
import ch07_strength as st  # noqa: E402


def test_faraday_iron():
    # 1 A/m2 for a year: q = 3.156e7 C; /(2*96485) mol; *55.85 g; /7.80 g/cm3
    grams = 3.15576e7 / (2 * 96485.332) * 55.85
    assert cor.rate(1, .05585 / 2, 7800) * cor.YEAR * 1000 == pytest.approx(grams / 7.8e6 * 1000, rel=1e-6)


def test_pit_growth_two_routes():
    assert cor.pit_time_stepped(3e-3) == pytest.approx(cor.pit_time(3e-3), rel=1e-6)
    assert cor.pit_depth(cor.pit_time(3e-3)) == pytest.approx(3e-3)


def test_crevice_two_routes():
    assert cor.crevice_depth_numeric(.25, 2e-5, 1e-3) == pytest.approx(cor.crevice_depth(.25, 2e-5, 1e-3), rel=1e-3)


def test_puddle_limit():
    assert cor.puddle(20, .1, 3000) == pytest.approx(20 / .1)
    assert cor.puddle(20, 0, 50) == pytest.approx(1000)


def test_condensate_ph_published():
    assert cor.ph_co2(3)[1] == pytest.approx(5.26, abs=.01)      # condensate2021


def test_hoop_against_lame():
    p = st.gauge_mpa()
    assert st.hoop(p) == pytest.approx(st.cylinder_exact(p, 250, 253, 250), rel=.01)


def test_life_share():
    assert st.life_share(.5, 1, .5, 3) == pytest.approx(st.life_share_stepped(.5, 1, .5, 3), rel=1e-4)
    assert st.life_share(.5, 1, .5, 3) + st.life_share(1, 3, .5, 3) == pytest.approx(1)


def test_class_curves_meet_the_printed_limits():
    for c, s in (("C", 78.2), ("D", 53.4), ("F", 39.8), ("W", 25.2)):
        assert st.cycles_to_failure(s, c) == pytest.approx(1e7, rel=.02)


def test_fe_hole_and_corner():
    k = [fe.hole(n)[0] for n in (6, 12, 24)]
    assert k[2] == pytest.approx(fe.heywood(.1), rel=.03)
    assert abs(k[2] - k[1]) < abs(k[1] - k[0])
    c = [fe.corner(n)[0] for n in (6, 12, 24)]
    assert c[2] / c[1] > c[1] / c[0] > 1.15              # no limit is approached


def test_ageing_ratio():
    assert st.life_ratio(116e3, 121, 134) == pytest.approx(math.exp(116e3 / 8.314463 * (1 / 407.15 - 1 / 394.15)))


def test_examples_by_hand():
    # tank: 4 F D c / delta with numbers written out
    i = 4 * 96485 * 2e-9 * .125 / .3e-3
    assert i == pytest.approx(.3216, rel=1e-3)
    assert 3 / (i * 1.171) == pytest.approx(7.97, abs=.02)
    # small vessel, class F
    assert 6.30e11 / 87.8 ** 3 / 2500 == pytest.approx(373, abs=2)
    assert 1.60e11 / 175.6 ** 3 / 2500 == pytest.approx(11.8, abs=.1)
    assert cor.puddle(35, .14, 500) == pytest.approx(250, rel=1e-6)


def test_two_range_ageing():
    # by hand: 116 kJ/mol from 150 to 111 C, 82 kJ/mol from 111 to 60 C
    a = math.exp(116e3 / 8.314463 * (1 / 384.15 - 1 / 423.15))
    b = math.exp(82e3 / 8.314463 * (1 / 333.15 - 1 / 384.15))
    assert st.life_ratio_two(150, 60) == pytest.approx(a * b) == pytest.approx(1450, rel=.01)


def test_bending_at_a_rigid_ring():
    assert st.edge_factor() == pytest.approx(1.82, abs=.01)
    assert st.edge_factor_numeric() == pytest.approx(st.edge_factor(), rel=.01)


def test_growing_shape_factor_leaves_less_time():
    left = st.life_share_shape(1, 3, .5, 3)
    assert .10 < left < .20 < st.life_share(1, 3, .5, 3)


def test_diffusion_ratio():
    # water viscosity 0.890, 0.404 and 0.206 mPa s at 25, 70 and 134 C (chapter 6 program)
    assert cor.diffusion_ratio(25, 134) == pytest.approx(407.15 / 298.15 * .890 / .206, rel=.03)
    assert cor.diffusion_ratio(25, 70) == pytest.approx(343.15 / 298.15 * .890 / .404, rel=.03)
