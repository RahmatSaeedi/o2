"""Chapter 34: hand calculations, second routes, and the values of the project that this chapter owns."""
import math

import pytest

import ch34_door as do
import ch34_life as li
import ch34_vessel as ve
from bookdata import read


@pytest.fixture(scope="module")
def v():
    return ve.results()


def test_owner_values_reproduced(v):
    own = {
        "chamber_load_diagonal": 600 * math.sqrt(2), "chamber_volume": v["volume"],
        "chamber_volume_rectangular_alternative": .66 * .66 * 1.35, "chamber_volume_use": 8 * .054 / v["volume"],
        "chamber_design_external_pressure": v["pe"], "chamber_wall_internal_pressure": v["ti"],
        "chamber_wall_external_pressure": v["te"], "chamber_wall_required": v["need"], "chamber_wall_nominal": v["tw"],
        "chamber_allowed_external_pressure": v["pcr"] / 3, "chamber_hoop_stress": v["hoop"],
        "jacket_inside_diameter": v["dj"], "jacket_wall_required": v["tj"], "jacket_wall_nominal": 4,
        "door_thickness_required": do.thickness(.3, 115), "door_deflection": do.door_state(.3, 29)[1],
        "door_load_design": .3 * math.pi / 4 * 1000, "door_load_operating": do.P_OP * math.pi / 4 * 1000,
        "door_load_per_bar": .3 * math.pi / 48 * 1000,
        "chamber_shell_mass": 7980 * math.pi * .958 * .008 * 1.35, "jacket_shell_mass": 7980 * math.pi * 1.050 * .004 * 1.35,
        "door_mass": 7980 * math.pi / 4 * 1.05 ** 2 * .03, "chamber_test_pressure": 1.3 * .3,
        "chamber_life_cycles": li.swings()[0],
        "door_load_operating_kabul": (read("design", "exposure_pressure_gauge_kabul") / 1000) * math.pi / 4 * 1000}
    for key, value in own.items():
        assert value == pytest.approx(read("design", key), rel=1e-3), key


def test_inside_pressure_against_lame():
    # exact inner stress of a thick cylinder with the rule's wall: never above S E, and close to it
    for p in (.3, 3.0, 20.0):
        t = ve.wall_inside(p, 476, 115, .85)
        ri, ro = 476, 476 + t
        exact = p * (ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2)
        assert .98 * 115 * .85 < exact <= 115 * .85


def test_buckling_routes():
    # rounded coefficients against the printed ones; simple rule; lobe by lobe; hand value
    assert 4.5 * math.pi / 10.5 ** .75 == pytest.approx(2.42, rel=2e-3)
    assert 4 * math.pi / (3 * math.sqrt(3)) == pytest.approx(2.42, rel=1e-3)
    p = ve.collapse(7, 966, 1350)
    assert p == pytest.approx(1.589, abs=.001)
    assert ve.simple_rule(7, 966, 1350) == pytest.approx(p, rel=.03)
    pn, n = ve.collapse_two_terms(7, 966, 1350)
    assert n == 5 and pn == pytest.approx(p, rel=.04)
    # a long tube: two lobes, both routes
    # the two-term form has n^2 where the ring has n^2 - 1, so for two lobes it is 4/3 of the ring value
    assert ve.collapse_two_terms(7, 966, 1e6)[0] == pytest.approx(4 / 3 * ve.collapse_long(7, 966), rel=1e-3)


def test_ring_equation_by_matrix():
    # EI (w'' + w)'' / r^3 = -P w'' around a ring: smallest eigenvalue 3
    np = pytest.importorskip("numpy")
    m = 240
    h = 2 * math.pi / m
    d2 = (np.roll(np.eye(m), 1, 1) + np.roll(np.eye(m), -1, 1) - 2 * np.eye(m)) / h ** 2
    # project on w with zero mean, on which d2 is invertible: -(w''+w) = P w  (P in EI/r^3)
    ev = np.sort(np.linalg.eigvalsh(-(d2 + np.eye(m))))
    ev = ev[ev > .01]
    assert ev[0] == pytest.approx(3, rel=1e-3)


def test_door_against_stepping_and_point_supports():
    a, b = do.door_state(.3, 29), do.plate_numerical(.3, 29)
    for x, y in zip(a, b):
        assert x == pytest.approx(y, rel=1e-3)
    assert do.overhang_stress(.3, 29, 525) == pytest.approx(do.plate_numerical(.3, 29, 525, loaded=500)[0], rel=1e-3)
    assert do.overhang_stress(.3, 29, 500) == pytest.approx(a[0])
    # three point supports: known coefficient 0.0362 of total load x a^2 / stiffness (recalled)
    whole = 5.3 / (64 * 1.3) / math.pi
    assert whole + do.centre_extra(3) == pytest.approx(.0362, rel=.02)
    assert do.wave_between_bars(.3, 29) < .1


def test_lost_bar_against_balance_and_limits():
    # all bars: equal shares; one lost: forces and moment balance; a straight continuous beam gives 1.75
    assert do.bar_shares() == pytest.approx([1.0] * 12)
    one = do.bar_shares((0,))
    assert sum(one) == pytest.approx(12) and one[1] == pytest.approx(one[11])
    assert sum(f * math.cos(math.pi * i / 6) for i, f in enumerate(one)) == pytest.approx(0, abs=1e-6)
    assert one[1] == pytest.approx(1.69, abs=.01) and 1.5 < one[1] < 1.75
    three = do.bar_shares((11, 0, 1))
    assert min(three) >= 0 and sum(three) == pytest.approx(12) and max(three) > 2.5
    # the closed coefficient gives the same wave as the solved boundary conditions
    dp, f = do.stiffness(29), .3 * math.pi * 500 ** 2
    wave = f * 500 ** 2 / math.pi / dp * sum(
        (2 * n + 1.3) * (1 - math.cos(n * math.pi / 12)) / (.7 * 3.3 * n * n * (n * n - 1)) for n in range(12, 721, 12))
    assert wave == pytest.approx(do.wave_between_bars(.3, 29), rel=1e-6)


def test_lift_of_a_door_held_outside_the_gasket():
    # slope of the edge for a support at the gasket itself, and a larger lift than slope x distance
    assert do.rim_lift(.3, 29, b=500.001) / .001 == pytest.approx(do.door_state(.3, 29)[2], rel=1e-2)
    assert .217 < do.rim_lift(.3, 29) < .26


def test_swings_counted_from_the_cycle_curve():
    # turning points of the printed curve: one swing to the exposure pressure, two back to 10 kPa
    import csv
    import os
    with open(os.path.join(ve.DATA, "ch34-cycle.csv"), encoding="utf-8") as fh:
        p = [float(r["door"]) + 1000 * ve.P_ATM for r in csv.DictReader(fh)]
    peaks = [b for a, b, c in zip(p, p[1:], p[2:]) if b > a and b >= c]
    assert sorted(round(x) for x in peaks if x > 100) == [150, 150, 304]
    n1, n2 = li.swings()
    assert n2 == pytest.approx(2 * n1)


def test_thick_plate_and_conduction():
    assert li.life(100, "F") / li.life(100, "F", 29) == pytest.approx((29 / 22) ** .75)
    assert li.slab_gap(50) == pytest.approx(.25, abs=.005)      # small Biot number: the hand result
    assert .30 < li.slab_gap(5000) < .35                        # condensing steam: larger
    # volume of the pool on a slope, summed in strips
    _, v = li.pool_on_slope(2.0, .01, 475)
    strips = sum(4 / 3 * math.sqrt(950) * (2 - .01 * (x + .5)) ** 1.5 for x in range(200))
    assert v == pytest.approx(strips, rel=1e-3)


def test_edge_bending_and_lag():
    assert li.edge_numerical(1.0, 479.5, 7) == pytest.approx(li.edge_factor() * 479.5 / 7, rel=2e-3)
    s, gap = li.lag_max()
    assert gap == pytest.approx(.25, abs=1e-6) and s == pytest.approx(2 * math.log(2), abs=2e-3)


def test_fatigue_curves_meet_and_miner():
    for c in "CDFGW":
        assert li.life(li.allowed_range(1e6, c), c) == pytest.approx(1e6)
        a, m, k, r = li.CLASS[c]
        assert (a / 1e7) ** (1 / m) == pytest.approx((k / 1e7) ** (1 / r), rel=.02)
    assert li.damage([(100, 3.15e5)], "F") == pytest.approx(.5)
