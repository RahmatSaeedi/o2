import math
import random

import pytest

from ch35 import ch35_chamber as C


def test_plate_length_by_hand_and_back():
    assert C.plate_length(950, 8) == pytest.approx(math.pi * 958)
    assert C.diameter_from_plate(C.plate_length(950, 8, 2, 2.25), 8, 2, 2.25) == pytest.approx(950)
    assert C.diameter_from_plate(math.pi * 950, 8) == pytest.approx(942)


def test_plate_agrees_with_numerical_integration():
    """Second route: solve D (phi'' + phi'/r - phi/r^2) = -P r/2 by finite differences, ring as edge spring."""
    t, a, lever, ri, rr = 29.0, C.DG / 2, 45.0, 1.7e6, 495.0
    dd, n = C.stiffness(t), 2000
    h = a / n
    lo, di, up, rhs = [0.0], [1.0], [0.0], [0.0]
    for k in range(1, n):
        r = k * h
        lo.append(1 / h ** 2 - 1 / (2 * r * h)), di.append(-2 / h ** 2 - 1 / r ** 2)
        up.append(1 / h ** 2 + 1 / (2 * r * h)), rhs.append(-C.P * r / 2 / dd)
    # phi = opening slope; edge: D (phi' + nu phi/a) = M0 - c phi
    c, m0 = C.EM * ri / rr ** 2, C.P * a / 2 * lever
    lo.append(-dd / h), di.append(dd / h + C.NU * dd / a + c), up.append(0.0)
    rhs.append(m0)
    cp, dp = [0.0] * (n + 1), [0.0] * (n + 1)
    cp[0], dp[0] = up[0] / di[0], rhs[0] / di[0]
    for k in range(1, n + 1):
        m = di[k] - lo[k] * cp[k - 1]
        cp[k], dp[k] = up[k] / m, (rhs[k] - lo[k] * dp[k - 1]) / m
    phi = [0.0] * (n + 1)
    phi[n] = dp[n]
    for k in range(n - 1, -1, -1):
        phi[k] = dp[k] - cp[k] * phi[k + 1]
    exact = C.door(t, lever, ri, rr)
    assert phi[n] == pytest.approx(exact["slope"], rel=3e-3)
    assert dd * 1.3 * phi[1] / h == pytest.approx(exact["m_centre"], rel=3e-3)
    assert h * sum(phi) == pytest.approx(exact["w"], rel=3e-3)


def test_door_alone_is_chapter_34():
    assert C.door(29, 0)["w"] == pytest.approx(C.d_("door_deflection"), rel=1e-3)
    assert C.door(29, C.largest_lever(29))["stress"] == pytest.approx(C.S)


@pytest.mark.parametrize("n", [2, 3, 5])
def test_roundness_moment_equals_ring_bending(n):
    """Second route: moment from the curvature of the extra deflection, E I (n2 - 1) w1 / R2."""
    e, r, t, w0, p = 186000, 479.5, 7.0, 2.0, 0.01
    i = t ** 3 / 12
    pcr = (n * n - 1) * e * i / r ** 3
    p = pcr / 4
    w1 = w0 * p / (pcr - p)
    m = e * i * (n * n - 1) / r ** 2 * w1
    assert 6 * m / t ** 2 == pytest.approx(C.roundness_stress(p, r, t, w0, pcr)[1])


def test_allowed_deviation_gives_the_allowable_stress():
    w = C.allowed_deviation(0.4, 480, 7, 1.6, 115)
    assert sum(C.roundness_stress(0.4, 480, 7, w, 1.6)) == pytest.approx(115)


def test_ring_roll_with_hoop_strain_of_every_fibre():
    couple, rc, i, th = C.ring_roll()
    n, total = 200, 0.0
    b, h = C.R_RING - C.DI / 2, C.RING_T
    for j in range(n):
        r = C.DI / 2 + (j + .5) * b / n
        for k in range(n):
            y = -h / 2 + (k + .5) * h / n
            total += C.EM * th * y / r * y * (b / n) * (h / n)
    assert total == pytest.approx(couple, rel=0.01)


def test_jacket_forces_balance():
    jt, _, sj = C.jacket_line_force(50)
    ac, aj = math.pi * 959 * 7, math.pi * 1051 * 3
    sc = -sj * aj / ac                                  # chamber in tension balances the jacket
    assert sj - sc == pytest.approx(C.EM * C.ALPHA * 50)
    assert jt == pytest.approx(3 * sj)


def test_groove_area_polygon():
    t, g, x = 8, 2, 8 * math.tan(math.radians(30))
    pts = [(0, 0), (g, 0), (g + x, t), (-x, t)]
    area = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))) / 2
    assert C.v_groove_area(8) == pytest.approx(area)


def test_random_parts_stay_inside_the_worst_case():
    rnd, g = random.Random(35), C.gap()
    draws = [sum(rnd.uniform(-t, t) for _, _, t in C.LINKS) for _ in range(40000)]
    assert max(map(abs, draws)) <= g["worst"] + 1e-12
    sd = math.sqrt(sum(x * x for x in draws) / len(draws))
    assert sd == pytest.approx(g["rss"] / math.sqrt(3), rel=0.02)
    assert g["min"] >= C.FREE - 1e-9 and g["max"] < C.STROKE < g["max"] + g["unmachined"]


def test_rim_beam_between_bars():
    s = 2 * math.pi * 525 / 12
    q = C.F_DOOR / (2 * math.pi * 525)
    assert C.between_bars(29) == pytest.approx(q * s ** 4 / 384 / (C.EM * C.rim_i(29)))
    assert C.rim_spring(29) == pytest.approx(192 * C.EM * C.rim_i(29) / (2 * s) ** 3)


def test_masses_against_design():
    b = {n: m for n, _, m in C.bill()}
    assert b["chamber shell"] == pytest.approx(C.d_("chamber_shell_mass") * 1200 / 1350, rel=1e-3)
    assert b["door plate"] == pytest.approx(C.d_("door_mass"), rel=1e-3)


def test_flat_pattern_wrapped_to_a_cylinder():
    """The sheet is drawn with the loading end below and the angle growing to the right: is that the outside?"""
    def cross(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    # x to the right and y up for a person at the loading side, z towards that person
    for angle in (0, 90, 180, 270):
        q = math.radians(angle)
        radial, growing = (math.sin(q), math.cos(q), 0.0), (math.cos(q), -math.sin(q), 0.0)
        up = (0.0, 0.0, -1.0)                                   # sterile end is the upper edge of the sheet
        look = tuple(-c for c in radial)                        # a person outside looks inwards
        right = cross(look, up)
        assert sum(a * b for a, b in zip(right, growing)) == pytest.approx(1.0)


def test_bridge_stress_in_both_cases():
    t, g, rr = 29.0, C.guide_ring_i(29), 495.0
    whole, half = (C.bridge_stress(t, C.door(t, 45, g * f, rr)["slope"]) for f in (1.0, 0.5))
    assert whole == pytest.approx(83, abs=0.5) and whole < C.S < half
    assert half == pytest.approx(186000 * 64.5 * 0.00531 / 495, rel=2e-3)


def test_closed_rim_on_twelve_supports():
    """Known results of a beam over many supports: equal shares, no net force, softer than clamped neighbours."""
    even = C.rim_on_supports(load=-1.0)
    assert all(r == pytest.approx(1.0) for r in even)
    up = C.rim_on_supports(raised=1.0)
    assert sum(up) == pytest.approx(0.0, abs=1e-9) and 12 < up[0] < 24
    away = C.rim_on_supports(load=-1.0, missing=True)
    assert sum(away) == pytest.approx(12.0) and away[0] == pytest.approx(0.0, abs=1e-9)
    assert away[1] == pytest.approx(1.746, abs=0.002)
    # worst pattern of seats inside one band: every second seat high. No support turns, so the clamped value 24 returns.
    assert sum(abs(x) for x in up) / 2 == pytest.approx(24)


def test_collapse_pressure_scaling_meets_chapter_34():
    assert C.collapse(C.d_("chamber_wall_external_pressure")) == pytest.approx(3 * C.PEXT, rel=3e-3)


def test_limits_hold_for_the_thinnest_accepted_wall():
    t, r = C.thinnest()
    assert sum(C.roundness_stress(C.PEXT, r, t, C.W0, C.collapse(t))) < C.S
    need, wall, neck = C.opening(C.NECK_ID + 2, t, C.TR_OUT, C.NECK_T - 1, 1)
    assert wall + neck > need
    need, wall, neck = C.opening(C.NECK_ID + 2, t, C.TR_OUT, 9, 1)
    assert wall + neck < need                                   # the neck of 10 mm of the first draft fails
    assert sum(C.jacket_line_force(C.DELTA_T_LIMIT)[:2]) / 3 < 0.85 * C.S


def test_revised_wall_and_bar():
    """7.38 is asked by yielding: the parabola of chapter 34 at the wall 6.38 gives three times the outside pressure."""
    t, sy = C.TR_OUT, 150.0
    do = C.DI + 2 * C.CA + 2 * t
    elastic = C.collapse(t) * do / (2 * t)                       # hoop stress at elastic collapse
    assert 2 * t / do * sy * (1 - sy / (4 * elastic)) == pytest.approx(3 * C.PEXT, rel=5e-3)
    assert C.WALL_NEED <= C.WALL_NOTE < C.T - C.MINUS - 0.2
    lost = C.rim_on_supports(load=-1.0, missing=True)[1] * C.F_BAR * 1.0125 ** 2      # pressure to the groove edge
    assert C.bar_stress(lost, 50) < C.S < C.bar_stress(lost, 40)
    need, wall, neck = C.opening(28.6, C.thinnest()[0], C.TR_OUT, 6, 1)
    assert wall + neck < need                                    # DN25, 7 mm drawn: 8 in the next revision
    need, wall, neck = C.opening(28.6, C.thinnest()[0], C.TR_OUT, 7, 1)
    assert wall + neck > need


def test_water_wedge_by_slices():
    n, slope, h0, r = 4000, 0.01, 2.35, C.DI / 2
    total = 0.0
    for k in range(n):
        h = (k + .5) / n * h0
        q = math.acos(1 - h / r)
        total += r * r * (q - math.sin(q) * math.cos(q)) * h0 / slope / n
    assert C.water_wedge(h0) == pytest.approx(total / 1e6, rel=2e-3)


def test_bar_tilt_from_the_drawing():
    """Straight bar touching the door edge (525) below and the bridge (465) above."""
    slot, bar = C.SLOT_H, C.BAR_H - 0.1
    angle = (slot - bar) / (525 - 465)
    assert C.gap()["parts"]["bar tilt"] == pytest.approx(angle * 20)
