"""Chapter 36: every relation against a hand calculation or a second route."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch36_results as r  # noqa: E402
import ch36_weld as w  # noqa: E402
from bookdata import read  # noqa: E402

Q, U, T = 1386.0, .0015, .008                     # W, m/s, m


def test_heat_input_by_hand():
    assert w.heat_input(12, 150, .0015) == pytest.approx(1.2e6)          # 1800 W / 1.5 mm/s


def test_field_carries_the_heat():
    """Energy stored in a slice far behind the source = heat per metre (conduction along the seam is small there)."""
    xi, n, dy = -.6, 400, .001
    stored = sum(2 * dy * T * w.RC * (w.field(Q, U, xi, (k + .5) * dy, T / 2, T, 20, 60) - 20) for k in range(n))
    assert stored == pytest.approx(Q / U, rel=.01)


def test_cooling_formulas():
    q = Q / U
    assert w.cooling_thin(q, T, 900, 480, 100) == pytest.approx(w.cooling_field(Q, U, T, 900, 480, 100), rel=.01)
    fast, thick = .02, .2                                               # fast source on a thick plate
    assert w.cooling_thick(Q / fast, 900, 480, 20) == pytest.approx(
        w.cooling_field_surface(Q, fast, thick, 900, 480, 20), rel=.02)
    t = w.limit_thickness(q, 900, 480, 100)
    assert w.cooling_thin(q, t, 900, 480, 100) == pytest.approx(w.cooling_thick(q, 900, 480, 100))


def test_melting_efficiency_limits():
    """A fast source on a thick plate reaches 1/e, on a thin plate sqrt(2/(pi e))."""
    q, u = 2.0e5, 1.0
    a = w.melted_area(q, u, .01, 25.0, 100)
    assert a * w.E_VOL / (q / u / 1000) == pytest.approx(1 / math.e, rel=.03)
    a = w.melted_area(q, u, .0008, 25.0, 4, 60)
    assert a * w.E_VOL / (q / u / 1000) == pytest.approx(math.sqrt(2 / math.pi / math.e), rel=.03)


def test_groove():
    assert w.v_area(8, 2, 60) == pytest.approx(16 + 64 * .57735, rel=1e-5)
    assert w.double_v_area(8, 2, 60) == pytest.approx(16 + 2 * 16 * .57735, rel=1e-5)


def test_ferrite_printed_examples():
    """Kotecki and Siewert 1992, tables 2 and 3: composition -> equivalents -> ferrite number."""
    a, b = w.equivalents(18.75, 9.90, .08, .05, .04)
    assert (a, b) == pytest.approx((18.83, 12.45), abs=.005)
    for x, y, fn in ((18.83, 12.45, 3.2), (20.30, 13.60, 4.6), (20.04, 13.39, 4.3)):
        assert w.ferrite(x, y) == pytest.approx(fn, abs=.3)
    assert w.mix((29.0, 11.90), (0.0, 17.58), .3) == pytest.approx((20.30, 13.60), abs=.01)


def test_purge_by_steps():
    c, v, n = .209, 0.0, 1e-4
    while c > 100e-6:
        c -= c * n
        v += n
    assert w.purge_volumes(.209, 100e-6) == pytest.approx(v, rel=1e-3)


def test_roll_radius_by_layers():
    """Second route: moment of an elastic-plastic strip added layer by layer, then elastic return."""
    e = w.EY / .91
    rm = w.roll_radius(479, 8, 280)
    n = 4000
    m = sum(max(-280, min(280, e * ((k + .5) * 8 / n - 4) / rm)) * ((k + .5) * 8 / n - 4) * 8 / n for k in range(n))
    assert 1 / (1 / rm - m / (e * 8 ** 3 / 12)) == pytest.approx(479, rel=2e-3)


def test_root_factor_equilibrium():
    """The linear stress in the rest of the wall carries the force at mid-wall, no moment left."""
    t, a, n = 7.0, 3.0, 7000
    rest, f = t - a, w.root_factor(t, a)
    mean, bend = t / rest, f - t / rest
    force = moment = 0.0
    for k in range(n):
        y = (k + .5) * rest / n                                          # from the open root
        s = mean + bend * (1 - 2 * y / rest)
        force += s * rest / n
        moment += s * (a + y - t / 2) * rest / n                         # about the middle of the plate
    assert force == pytest.approx(t)
    assert moment == pytest.approx(0, abs=1e-6)


def test_life_with_open_root():
    """Half of the wall not welded: factor 8; one large and two small swings with a pencil, and the revised cycle."""
    c, y = 479.5 / 7 * 8, 54962 / 20
    first = 1 / ((.2942 * c) ** 3 / 1.6e11 + 2 * (.14 * c) ** 3 / 1.6e11) / y
    revised = 1 / ((.30778 * c) ** 3 / 1.6e11 + 3 * (.14 * c) ** 3 / 1.6e11) / y
    assert r.root_life(7, 479.5, 3.5, .2942, .14, 2) / y == pytest.approx(first)
    assert first == pytest.approx(read("revised_vessel", "open_root_life_3500um_first_cycle"), rel=2e-3)
    assert revised == pytest.approx(read("revised_vessel", "open_root_life_3500um_revised_cycle"), rel=2e-3)


def test_slab_path_and_contrast():
    assert w.slab_path(.02, 3, 0) == 3
    assert w.slab_path(.02, 3, 30) == pytest.approx(.04)
    assert w.contrast(.2957, 1) == pytest.approx(.256, abs=.001)


def test_small_formulas():
    assert w.bend_strain(8, 32) == pytest.approx(.2)
    assert w.found(.05, 2) == pytest.approx(.0975)
    assert w.shrinkage(.924e6, 8) == pytest.approx(1.76e-5 * .924e6 / (7954 * 592 * .008) * 1000)


def test_published_window():
    assert read("ch36", "weld_travel_speed_slowest") == pytest.approx(72)
    assert read("ch36", "weld_travel_speed_slowest") < r.SPEED < read("ch36", "weld_travel_speed_fastest")


def test_door_volume_by_rings():
    p, a, t = .39, 500.0, 30.0
    d, k = w.EY * t ** 3 / 12 / .91, 5.3 / 1.3
    v = sum(p * (a * a - x * x) * (k * a * a - x * x) / 64 / d * 2 * math.pi * x * a / 2000 for x in ((i + .5) * a / 2000 for i in range(2000)))
    assert w.door_volume(p, a, t) == pytest.approx(v, rel=1e-5)
    # same formula as chapter 34 (corroded plate, hot modulus)
    assert w.door_bow(.3, 500, 29) * w.EY / 186000 == pytest.approx(read("design", "door_deflection"), rel=1e-3)


def test_shell_growth_by_strains():
    p, rad, t, e = .39, 479.0, 8.0, w.EY
    h, x = p * rad / t, p * rad / 2 / t
    assert w.shell_growth(p, rad, t) == pytest.approx(2 * (h - .3 * x) / e + (x - .3 * h) / e)


def test_start_of_seam():
    """No loss: the rise after one pass is the thin-plate formula, and the rises add; with loss it is colder."""
    q = Q / U
    assert w.start_of_seam(q, T, 534, 1) == pytest.approx(150, abs=.5)
    assert w.start_of_seam(q, T, 800, 2) == pytest.approx(20 + 106.3 + 75.1, abs=.5)
    assert w.start_of_seam(q, T, 800, 2, 8) < 150 < w.start_of_seam(q, T, 800, 2)


def test_every_pass_of_the_draft_melts_its_walls():
    root = w.melted_area(w.ETA * r.ROOT_V * r.ROOT_A, r.ROOT_U / 60000, T, r.T_SHOP)
    assert r.ROOT_WIRE <= .7 * root
    assert 5 * r.deposit() + r.ROOT_WIRE == pytest.approx(1.1 * w.v_area(8, 2, 60))
    assert .16 * .70 * 1800 * 60 / 95 / w.E_VOL >= r.deposit() / .7          # both inputs low at the top of the range


def test_field_by_hand():
    """3.5 mm beside and 1.4 mm behind the arc: source and two mirror images with a pencil."""
    k, a = 24.96, 5.30
    rise = sum(1386 / (2 * math.pi * k * d / 1000) * math.exp(-1.5 * (d - 1.4) / 2 / a) for d in (3.770, 16.438, 16.438))
    assert rise == pytest.approx(1804, abs=3)
    assert w.field(1386, .0015, -.0014, .0035, 0, .008, 100) - 100 == pytest.approx(rise, abs=12)
