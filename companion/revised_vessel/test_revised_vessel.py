"""Independent checks of revised_vessel.py: other methods, the chapters' own programs, limits."""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for folder in ("", "ch34", "ch35", "ch36", "ch37", "ch39"):
    sys.path.insert(0, os.path.join(ROOT, folder))
sys.path.insert(0, HERE)

import revised_vessel as r  # noqa: E402
from bookdata import read  # noqa: E402

V = r.values()


def close(a, b, rel=1e-3):
    assert abs(a - b) <= rel * abs(b), (a, b)


def test_swings_counted_on_the_pressure_curve():
    low, high, top = 10.0, 150.0, 304.2
    curve = [90.75, low, high, low, high, low, high, top, 90.75]        # last pulse does not come back down
    rises = [b - a for a, b in zip(curve, curve[1:]) if a == low]
    assert len(rises) == 3                                              # two small, one that runs on to the top
    assert curve.count(low) == read("design", "vacuum_pulses")
    close(V["swings"], 3 * read("design", "chamber_life_cycles"), 1e-12)
    curve = [90.75] + [low, high] * 3 + [low, 317.8, 90.75]             # revised cycle: every pulse falls back
    assert curve.count(low) == read("revised_steam", "evacuations_per_cycle") == 4
    close(r.swings(4)[2], 4 * read("design", "chamber_life_cycles"), 1e-12)


def test_wall_against_chapter_34():
    import ch34_vessel as c
    close(V["te"], read("design", "chamber_wall_external_pressure"))
    for sy, t in ((150.0, V["ty"]), (131.0, V["tr"])):
        close(c.johnson(t, c.outside(t), c.LENGTH, sy)[3], 3 * r.P_EXT, 1e-6)
    close(V["allow7"], 0.4768, 1e-3)


def test_drawing_limits_leave_no_hole():
    assert V["limit"] >= V["ty"] + r.CA > V["limit"] - 0.1
    assert V["before"] - r.U_GAUGE - r.POLISH >= V["limit"] - 1e-9      # worst reading, then polish
    assert 0 < V["grind"] - r.POLISH < 0.1
    assert V["tr"] + r.CA > V["plate"] - r.POLISH                       # the open point: yield stress 131 MPa


def test_roundness_by_bisection_and_with_chapter_35():
    import ch35_chamber as c
    lo, hi = 0.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if r.roundness(V["thin"], mid) < r.S else (lo, mid)
    close(V["round_calc"], lo, 1e-6)
    t, rm = V["thin"], 476 + V["thin"] / 2
    close(V["round_calc"], c.allowed_deviation(c.PEXT, rm, t, c.collapse(t), c.S), 1e-3)
    assert V["round_calc"] > 1.9


def test_necks_against_chapter_35():
    import ch35_chamber as c
    for bore, key, drawn in ((56.0, "neck_n2", 13), (28.6, "neck_dn25", 7)):
        need, a, b = c.opening(bore, V["thin"], V["ty"], V[key] - 1, 1.0)
        close(a + b, need, 1e-6)
        need, a, b = c.opening(bore, V["thin"], V["ty"], drawn - 1, 1.0)
        assert (a + b > need) == (drawn == 13)


def test_share_against_the_finite_elements_of_chapter_35():
    import ch35_chamber as c
    f = c.rim_on_supports(load=1.0, missing=True)
    close(V["share"], abs(f[1]), 1e-6)


def test_bars():
    close(V["f2"] / V["f1"], 1.0125 ** 2, 1e-9)
    assert V["drawn"]["lost"] > r.S > V["new"]["lost"] * 1.2
    close(V["new"]["lost"] / V["drawn"]["lost"], 40 / 50, 1e-9)
    assert V["new"]["step"] > 0.03


def test_root_life_against_chapter_36():
    import ch36_weld as w
    big, small = 0.29420, 0.140
    f = 7 / 3.5 * (1 + 3 * 3.5 / 3.5)
    dam = 1 / w.swings_to_failure(f * big * 479.5 / 7) + 2 / w.swings_to_failure(f * small * 479.5 / 7)
    close(r.root_life_years(3.5), 1 / dam / (54962 / 20), 2e-3)
    close(r.root_life_years(3.5, 3), 10.5, 5e-3)                        # what the chapter printed
    big = 0.3078
    dam = 1 / w.swings_to_failure(f * big * 479.5 / 7) + 3 / w.swings_to_failure(f * small * 479.5 / 7)
    close(r.revised_life(3.5), 1 / dam / (54962 / 20), 2e-3)


def test_door_damage_with_chapter_34():
    assert abs(V["used"]["F", "first"] - 0.496) < 0.002 and abs(V["used"]["G", "first"] - 1.250) < 0.003
    by_hand = 0.5 * (0.3078 / 0.2942) ** 3                              # the large swing alone; one more small swing adds the rest
    assert by_hand < V["used"]["F", "revised"] < by_hand * 1.12 < 1 < V["used"]["G", "revised"]


def test_door_energy_by_rings():
    a, t, e, p = 500.0, 30.0, 200000.0, 0.39
    stiff = e * t ** 3 / 10.92
    n, vol = 4000, 0.0
    for i in range(n):
        x = (i + 0.5) * a / n
        w = p * (a * a - x * x) * (5.3 / 1.3 * a * a - x * x) / (64 * stiff)
        vol += w * 2 * math.pi * x * a / n
    close(r.door_energy(t, e, p), p * vol / 2000, 1e-5)
    close(V["pump_doors"] - V["pump_stiff"], 2 * r.door_energy(30, 200000.0, 0.39), 5e-3)


def test_air_energy_by_steps():
    p1, p, v = 0.39 + 0.09075, 0.0, 0.95691
    v2, n, work = v * (p1 / 0.09075) ** (1 / 1.4), 20000, 0.0
    for i in range(n):
        x = v + (i + 0.5) * (v2 - v) / n
        work += p1 * (v / x) ** 1.4 * (v2 - v) / n
    close(r.air_energy(0.39, 0.09075)[0], work * 1000, 1e-4)
    close(r.air_energy(0.39, 0.09075)[1], (work - 0.09075 * (v2 - v)) * 1000, 1e-4)


def test_lag_by_the_series_solution():
    """Perfect films: mean of a slab heated on one face, sum over its series."""
    def cold(fo):
        return sum(8 / ((2 * i + 1) ** 2 * math.pi ** 2) * math.exp(-((2 * i + 1) * math.pi / 2) ** 2 * fo) for i in range(60))
    for walls, lag in (((3, 7), V["lags"][0]), ((4, 8), V["lags"][1])):
        ratio = (walls[1] / walls[0]) ** 2
        close(lag, max(cold(x / 1000) - cold(ratio * x / 1000) for x in range(1, 1500)), 5e-3)


def test_no_bound_for_every_film():
    """The old claim "at most 0.384 of the step" is false; the slow start keeps the limit."""
    assert V["lags"][0] * 114 > 45 and V["lags"][3] > V["lags"][0]
    lumped = 8000 * 500 * 0.008 * 10 / 60 / 200 - 8000 * 500 * 0.004 * 10 / 60 / 5000
    close(V["ramp"], lumped, 1e-9)
    assert V["ramp"] < 45


def test_release_setting():
    assert V["setting"] + r.SENSOR <= V["release"] / 1000 < 0.13
    close(V["release"] * math.pi / 4 * 1.0125 ** 2, 100, 1e-9)


def test_dn25_pipe():
    """w L2 / 10 lies between the two models; the sign of the deviation from 10.3 MPa differs from DN20."""
    z = math.pi / 32 * (33.4 ** 4 - 27.86 ** 4) / 33.4
    close(r.weight_stress(2100, *r.PIPE25), 0.107 * 0.0395 * 2100 ** 2 / z, 1e-6)
    assert r.weight_stress(2100, *r.PIPE25) < 10.3 < r.weight_stress(2100, r.PIPE_OD, r.PIPE_WALL, r.PIPE_W)
    assert V["sup25"][1] > V["sup"][1] > 3


def test_temperature_limit_against_chapter_35():
    import ch35_chamber as c
    jac, steam, _ = c.jacket_line_force(V["limit_k"])
    close((jac + steam) / (c.TJ - c.CA), 0.85 * c.S, 1e-3)


def test_jacket_between_ring_theory_and_long_tube():
    import ch34_vessel as c
    t, do = 2.7, 1048 + 5.4
    assert c.collapse_long(t, do - t) < r.jacket_collapse()
    close(r.jacket_collapse(), c.collapse_two_terms(t, do - t, 1200)[0], 0.12)   # sum over whole lobes
    close(r.cold_start_steam(816.1), 21.7, 3e-3)


def test_supports_against_chapter_39():
    import ch39_site as s
    m = s.main_pipe()
    close(V["sup20"][1], 1000 * s.level_tolerance(m["w"], 2.0, 200e9 * m["inertia"], 0.01), 0.02)
    assert V["sup"][1] > 3.0 and V["sup"][0] > 3.0


def test_three_millimetres_with_random_errors():
    """A single span with both supports anywhere inside +-3 mm never rises more than the fall allows."""
    rnd, ei, w, l = random.Random(1), r.pipe_ei(), r.PIPE_W, 2100.0
    for _ in range(2000):
        a, b = rnd.uniform(-3, 3), rnd.uniform(-3, 3)
        assert w * l ** 3 / (24 * ei) + (b - a) / l < 0.01


def test_saddle_by_moments():
    w = V["test_chamber"] * 9.80665 / 1000
    close(V["saddle"] * 800, w * 510, 1e-9)
    close(V["saddle"], 14.75, 2e-3)


def test_corridor_by_angles():
    need = max((3400 * math.sin(a) * math.cos(a) + 900) / (math.sin(a) + math.cos(a))
               for a in (math.pi / 2 * i / 5000 for i in range(5001)))
    close(r.corridor(3400, 900) - 200, need, 1e-6)
    close(r.corridor(r.longest(900, 2000), 900), 2000, 1e-9)


def test_published_file_is_current():
    for key, rec in r.records(V).items():
        close(read("revised_vessel", key), rec["value"], 1e-9)
