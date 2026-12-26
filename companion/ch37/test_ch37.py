"""Second routes for the relations of chapter 37."""
import itertools
import math

import numpy as np

import ch37_pipe as P
import ch37_skid as K
from ch37_results import DT, LENGTH, MOVE1, MOVE2, RUNS


def test_project_line_and_opening_answer():
    assert abs(LENGTH - 40 / 1.3 * 1000) < 40                        # 30.8 m against 40 m less 30 %
    assert abs(MOVE1 - 35.6) < 0.05 and abs(MOVE2 - 26.1) < 0.05     # 16e-6 x 15000 x 148.4 by hand; chapter 25
    need = [P.leg_length(200e3, 26.7, m, 103) for m in (MOVE1, MOVE2)]
    assert sum(need) > RUNS[1] > P.leg_length(200e3, 26.7, MOVE1 + MOVE2, 103)     # no place for a clamp; fine without
    worst = [max(P.leg_stress(200e3, 26.7, MOVE1, c), P.leg_stress(200e3, 26.7, MOVE2, RUNS[1] - c)) for c in range(100, 3400)]
    assert 155 < min(worst) < 165


def test_wall_against_the_exact_thick_cylinder():
    """Mean of Lame's hoop stress over the wall times 2t equals P d; the code factor 0.4 is near it."""
    p, od, s = 5.0, 26.7, 110.0
    t = P.wall_thickness(p, od, s)
    ri, ro = od / 2 - t, od / 2
    inner = p * (ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2)            # largest stress, at the inside
    assert abs(inner / s - 1) < 0.01


def test_leg_formula_against_the_frame():
    """A leg whose two ends cannot rotate: the frame must give 3 E D y / L^2 and 12 E I y / L^3."""
    sec, e, leg = P.DN20, 200e3, 2000.0
    # a stiff run is imitated by "x y r" supports: heat a short straight run that ends in the leg
    nodes, u, m, react = P.frame([(0, 0), (20000, 0), (20000, leg)], sec, e, 0.0, [(0, 0.0, "fix"), (1, leg, "fix")])
    assert m < 1e-6                                                  # no heat, no stress
    y, ei = 10.0, e * sec.inertia
    k = np.array([[12, 6 * leg], [6 * leg, 4 * leg ** 2]]) * ei / leg ** 3
    force, moment = k @ np.array([y, 0.0])                           # move y, no rotation
    assert math.isclose(force, P.leg_force(e, sec, y, leg), rel_tol=1e-12)
    assert math.isclose(moment / sec.modulus, P.leg_stress(e, sec.od, y, leg), rel_tol=1e-12)


def test_frame_balance_and_free_expansion():
    for clamp in (None, 1886):
        s, f, react, u, nodes = P.line_model(RUNS, clamp, 2100, DT)
        for axis in ("x", "y"):
            assert abs(sum(v for k, v in react.items() if k[2] == axis)) < 1e-3   # forces of the supports balance
        for place, move in (((RUNS[0], 0.0), MOVE1), ((RUNS[0], RUNS[1]), -MOVE2)):
            i = min(range(len(nodes)), key=lambda n: abs(nodes[n][0] - place[0]) + abs(nodes[n][1] - place[1]))
            assert abs(u[3 * i] - move) < 0.2                        # the leg is too soft to stop the runs


def test_still_point():
    """The hand shape of the leg against the frame, which knows that the corners turn."""
    still = P.still_point(MOVE1, MOVE2) * RUNS[1]
    assert abs(still - 1930) < 5
    force = [P.line_model(RUNS, c, 2100, DT)[1] for c in (still, 500)]
    assert force[0] < 0.05 * force[1]                                # nothing to hold where nothing moves
    free = P.line_model(RUNS, None, 2100, DT)[0]
    assert abs(P.line_model(RUNS, still, 2100, DT)[0] / free - 1) < 0.05


def test_warm_up_clamp():
    """Only the first run hot: forces balance, the clamp at 1.93 m pushes less than one at 0.5 m, stress stays low."""
    still = P.still_point(MOVE1, MOVE2) * RUNS[1]
    warm = {c: P.line_model(RUNS, c, 2100, (DT, 0, 0)) for c in (still, 500)}
    for s, f, react, u, nodes in warm.values():
        assert abs(sum(v for k, v in react.items() if k[2] == "x")) < 1e-3
    assert warm[still][0] < 103 < warm[500][0] and warm[still][1] < 0.2 * warm[500][1]
    same = [P.line_model(RUNS, still, 2100, d)[0] for d in (DT, (DT, DT, DT))]
    assert math.isclose(*same)


def test_four_spans():
    """Three-moment equations against the known 3/28 of a beam table."""
    assert math.isclose(P.four_span_moment(), 3 / 28)


def test_worst_sling_leg():
    """Two diagonal legs, one at each end: moments along the frame give the pump-end leg all of F1."""
    m, xg, _ = K.centre(K.PARTS)
    h, legs = 1.6, ((0.5, 0.45), (2.9, -0.45))
    a = np.array([[1.0, 1.0], [legs[0][0] - xg, legs[1][0] - xg]])
    up = np.linalg.solve(a, [m * K.G, 0.0])                         # vertical parts
    for (x, y), v in zip(legs, up):
        size = math.sqrt((x - xg) ** 2 + y ** 2 + h ** 2)
        assert math.isclose(v * size / h, K.sling(v, 1, K.leg_angle(h, x - xg, y)))
    assert math.isclose(up[0], K.lug_loads(m, xg, 0.5, 2.9)[0]) and up[0] > 1.3 * m * K.G / 2 * 0.98


def test_buckling_by_a_matrix():
    """Smallest force that bends a hinged column, by finite differences."""
    sec, L, n = P.DN20, 2000.0, 200
    h = L / n
    a = (np.diag([2.0] * (n - 1)) - np.diag([1.0] * (n - 2), 1) - np.diag([1.0] * (n - 2), -1)) / h ** 2
    load = P.E_COLD * sec.inertia * np.linalg.eigvalsh(a)[0]
    assert math.isclose(load / (P.E_COLD * sec.area * P.ALPHA), P.buckling_rise(sec, L), rel_tol=1e-3)


def test_sag_slopes_by_integration():
    w, L, e, i, n = 0.0281, 2100.0, 200e3, P.DN20.inertia, 20000
    x = np.linspace(0, L, n + 1)
    for kind, m0 in (("single", 0.0), ("long", w * L * L / 12)):
        m = w * x * (L - x) / 2 - m0                                 # bending moment
        slope = np.concatenate(([0], np.cumsum((m[1:] + m[:-1]) / 2) * L / n)) / (e * i)
        slope -= slope[n // 2]                                       # level in the middle
        assert math.isclose(max(abs(slope)), P.sag_slope(w, L, e, i, kind), rel_tol=1e-4)
        y = np.cumsum((slope[1:] + slope[:-1]) / 2) * L / n
        assert math.isclose(max(abs(y)), P.sag(w, L, e, i, kind), rel_tol=1e-3)


def test_purge_step_by_step():
    c, n, dn = 209500.0, 0.0, 1e-4
    while c > 50:
        c += (10 - c) * dn
        n += dn
    assert abs(n - P.purge_volumes(209500, 50, 10)) < 0.002


def test_sample_by_counting():
    draws = list(itertools.combinations(range(15), 3))
    assert math.isclose(sum(1 for d in draws if 0 not in d and 1 not in d) / len(draws), P.miss_probability(15, 2, 3))


def test_energies_by_integration():
    p1, p2, v, g = 1.19e6, 90.75e3, 0.0122, 1.4
    v2 = v * (p1 / p2) ** (1 / g)
    x = np.linspace(v, v2, 200001)
    p = p1 * (v / x) ** g
    work = float(np.sum((p[1:] + p[:-1]) / 2 * np.diff(x)))
    assert math.isclose(work, P.gas_energy(p1, p2, v), rel_tol=1e-6)


def test_skid():
    assert math.isclose(K.corridor_width(3.4, 0.9), K.corridor_width_search(3.4, 0.9), rel_tol=1e-6)
    m, x, z = K.centre(K.PARTS)
    a, b = K.lug_loads(m, x, 0.5, 2.9)
    assert math.isclose(a + b, m * K.G) and math.isclose(a * 0.5 + b * 2.9, m * K.G * x)
    assert K.gaps(K.example_pack()) == {"J07": ["heat 2"], "J11": ["purge"]}


def test_revised_values():
    """The revised pressures and the DN25 leg, from the relations themselves."""
    from ch37_results import LEG2
    pr = P.read("revised_water", "high_pressure_pipe_design_pressure")
    pt = P.read("revised_water", "high_pressure_pipe_test_pressure")
    assert math.isclose(1.5 * pr, pt) and pt > 2.28 > 2.07 > pr      # the housings stay out of the pipe test
    assert P.wall_thickness(pr, 21.3, P.allowable(20)) < 0.2 * 0.875 * 2.11
    cold = 1.05 * P.growth(26000, DT + 17)                           # 5 C on the day of assembly instead of 22
    assert P.leg_stress(200e3, 33.4, cold, 3500) > 103 > P.leg_stress(200e3, 33.4, cold, LEG2)
