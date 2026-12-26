"""Chapter 39: every formula against a hand calculation, a published case or a second route."""
import itertools
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import pytest  # noqa: E402
import ch39_loads as lo  # noqa: E402
import ch39_site as si  # noqa: E402


def test_masses_by_hand():
    m = lo.masses()
    assert m["dry"] == pytest.approx(1400.9 + 410, abs=.1)
    assert m["service"] - m["dry"] == pytest.approx(106)
    assert m["jacket_water"] == pytest.approx(math.pi / 4 * (1.046**2 - .966**2) * 1.35 * 998, rel=1e-9)


@pytest.mark.parametrize("gap", [0, .3, .6, 1.5])
def test_feet_by_solving_the_springs(gap):
    assert lo.four_feet(14.83, 20, gap) == pytest.approx(lo.four_feet_solved(14.83, 20, gap), abs=2e-3)


@pytest.mark.parametrize("gap", [0, .3, 1.5])
def test_feet_under_moments_without_moment(gap):
    if gap < 14.83 / 20:                                                 # beyond that two feet carry and no single position exists
        assert lo.feet_under_moments(14.83, 0, 0, .9, 1.3, 20, gap) == pytest.approx(lo.four_feet(14.83, 20, gap))


def test_earthquake_on_uneven_feet():
    """Equal feet give the formula; a small gap adds k gap / 4 to the foot and to the pull; a large one adds less."""
    w, sds = 18.8, .537
    q = lo.quake(w, sds, 1.05, .9, 1.3)
    foot, pull = lo.quake_uneven(w, sds, 1.05, .9, 1.3, 20, 0)
    assert (foot, pull) == pytest.approx((q["foot"], q["pull"]))
    foot3, pull3 = lo.quake_uneven(w, sds, 1.05, .9, 1.3, 20, .3)
    assert (foot3 - foot, pull3 - pull) == pytest.approx((1.5, 1.5))
    assert lo.quake_uneven(w, sds, 1.05, .9, 1.3, 20, .94)[0] < foot + 4.7


def test_tank_load_gives_the_same_moment():
    w, s, d, b = 51.4, 4.5, 1.9, 1.9
    n = 4000
    moment = w / 2 * s / 2 - sum(w / d * (d / 2 / n) * ((i + .5) * d / 2 / n) for i in range(n))
    assert lo.equivalent_uniform_tank(w, s, d, b) * b * s**2 / 8 == pytest.approx(moment, rel=1e-6)


def test_uniform_load_gives_the_same_moment():
    w, s, f, b = 14.83, 4.5, 1.3, 1.9
    q = lo.equivalent_uniform(w, s, f, b)
    assert q * b * s**2 / 8 == pytest.approx(w / 2 * (s - f) / 2)


@pytest.mark.parametrize("weight,length,pull,shear", [(3800, 51.88, 4787, 2356), (4200, 63.88, 5105, 2604), (4700, 75.88, 5571, 2914)])
def test_anchor_formula_against_the_published_california_case(weight, length, pull, shear):
    """OPM-0484, sheet 5 (slab on grade): SDS 2.12, centre 42 in high, anchors 35 in apart across; pounds and inches."""
    q = lo.quake(weight, 2.12, 42, 35, length)
    assert q["eh"] / weight == pytest.approx(.954, abs=1e-3)
    assert q["ev"] / weight == pytest.approx(.424, abs=1e-3)
    assert q["pull"] == pytest.approx(pull, rel=.003)
    assert q["shear"] == pytest.approx(shear, rel=.003)


def test_corner_by_moving_the_rectangle():
    """Second route: corner points of the rectangle; the outer side touches both outer walls, the inner side must clear."""
    a, length = 1.6, 1.8
    best = 9
    for i in range(1, 900):
        t = math.radians(i / 10)
        p, q = (length * math.cos(t), 0), (0, length * math.sin(t))
        far = abs((q[0] - p[0]) * (p[1] - a) - (p[0] - a) * (q[1] - p[1])) / length
        best = min(best, far)
    assert lo.corner_room(a, a, length) == pytest.approx(min(best, a), abs=1e-4)
    assert lo.corner_equal(a, length) == pytest.approx(lo.corner_room(a, a, length), abs=1e-4)


def test_lashing_balance():
    w, n = 14.67, lo.lashings(14.67, .8, .3, 4, 80)
    assert .3 * (w + 2 * n * 4 * math.sin(math.radians(80))) == pytest.approx(.8 * w)


def test_network_by_listing_every_path():
    acts = si.ACTIVITIES
    followers = {k: [n for n, (_, p) in acts.items() if k in p] for k in acts}

    def paths(k):
        return [[k]] if not followers[k] else [[k] + r for n in followers[k] for r in paths(n)]
    lengths = {tuple(p): sum(acts[k][0] for k in p) for p in paths("A")}
    longest = max(lengths, key=lengths.get)
    net = si.network(acts)
    assert lengths[longest] == net["L"][1] == 39
    assert set(longest) == {k for k, v in net.items() if v[4] == 0}
    for k in acts:                                                       # float = longest path - longest path through k
        assert net[k][4] == 39 - max(v for p, v in lengths.items() if k in p)


def test_pipe_slope_by_integration():
    w, span, ei = 30.4, 2.5, 2624
    n = 20000
    dx = span / n
    slope = sum((w * span * x / 2 - w * x * x / 2) * dx for x in ((i + .5) * dx for i in range(n // 2))) / ei
    assert slope == pytest.approx(si.sag_slope(w, span, ei), rel=1e-6)
    assert si.sag_slope(w, si.greatest_span(w, ei, .01), ei) == pytest.approx(.01)


def test_pocket_condition_from_the_shape():
    """A pocket exists when the pipe rises somewhere in the flow direction."""
    w, ei = 30.4, 2624

    def rises(span):
        y = [-.01 * x - w * x * (span**3 - 2 * span * x * x + x**3) / (24 * ei) for x in (span * i / 1000 for i in range(1001))]
        return any(b > a + 1e-12 for a, b in zip(y, y[1:]))
    limit = si.greatest_span(w, ei, .01)
    assert not rises(limit * .98) and rises(limit * 1.02)


def test_support_error_from_the_shape():
    w, ei, slope, span = 28.1, 2473, .01, 2.0
    allowed = si.support_error(w, span, ei, slope)

    def rises(e):                                                        # the lower support stands e too high
        y = [-(slope - e / span) * x - w * x * (span**3 - 2 * span * x * x + x**3) / (24 * ei) for x in (span * i / 1000 for i in range(1001))]
        return any(b > a + 1e-12 for a, b in zip(y, y[1:]))
    assert not rises(allowed * .98) and rises(allowed * 1.02)
    b = si.best_span(w, ei, slope)
    assert all(si.support_error(w, b, ei, slope) >= si.support_error(w, x / 100, ei, slope) for x in range(50, 280))


def test_level_tolerance_limits():
    """Without weight: two supports on a stiff pipe of one span allow s L / 2 each; a load pattern of alternating errors on
    many spans turns the pipe by 3 e / L, so the worst pattern allows less than s L / 3."""
    assert si.level_tolerance(0.0, 2.0, 2473, .01, spans=1) == pytest.approx(.01)
    assert si.level_tolerance(0.0, 2.0, 2473, .01, spans=6) < .02 / 3
    assert si.level_tolerance(28.1, si.greatest_span(28.1, 2473, .01), 2473, .01, spans=1) == pytest.approx(0, abs=1e-9)


def test_continuous_pipe_by_finite_differences():
    """Second route: the bent pipe on 3 spans as a chain of small elements with stiff springs at the supports, solved by relaxation
    of the energy; compared with the slope limit at the tolerance itself."""
    np = pytest.importorskip("numpy")
    w, ei, span, slope, spans, m = 28.1, 2473.0, 2.0, .01, 3, 40
    n, h = spans * m + 1, span / m
    k = np.zeros((n, n))
    for i in range(1, n - 1):
        v = np.zeros(n)
        v[i - 1:i + 2] = 1, -2, 1
        k += ei / h**3 * np.outer(v, v)
    load = -w * h * np.ones(n)
    at = [i * m for i in range(spans + 1)]
    free = [i for i in range(n) if i not in at]
    e = si.level_tolerance(w, span, ei, slope, spans=spans)

    def rise(size):
        worst = -9.0
        for signs in itertools.product((1, -1), repeat=spans + 1):
            y = np.zeros(n)
            y[at] = [size * s for s in signs]
            y[free] = np.linalg.solve(k[np.ix_(free, free)], load[free] - k[np.ix_(free, at)] @ y[at])
            worst = max(worst, float(np.max(np.diff(y) / h)))
        return worst
    assert rise(e) == pytest.approx(slope, rel=.02)


def test_agrees_with_chapter_25():
    p = si.main_pipe()
    assert si.E_S * p["inertia"] == pytest.approx(2473, rel=2e-3)
    assert si.greatest_span(p["w"], si.E_S * p["inertia"], .01) == pytest.approx(2.76, abs=.01)


def test_leg_is_a_guided_beam():
    od, delta, stress = .0269, .0366, 100e6
    leg = si.leg_length(od, delta, stress)
    inertia = 1.3122e-8
    force = 12 * si.E_S * inertia * delta / leg**3
    assert force * leg / 2 * od / (2 * inertia) == pytest.approx(stress)


def test_fault_loop_by_hand():
    f = si.fault()
    assert f["loop"] == pytest.approx(.15 + 2 * .0175 * 45 / 10 * 1.2)
    assert f["current"] > si.BREAKER * si.MAGNETIC > si.fault(si.BAD_JOINT)["current"]


def test_pressure_linear_against_exact():
    di = .0348
    exact = 1090.75 - si.pressure_after_cooling(1090.75, 20.5, 19.5, di, si.WALL)
    assert exact == pytest.approx(si.pressure_per_degree(20, di, si.WALL), rel=.02)


def test_water_properties_near_20C():
    beta, kappa = si.water_beta_kappa(20, p=101.325)
    assert beta == pytest.approx(2.07e-4, rel=.01) and kappa == pytest.approx(4.59e-10, rel=.01)


def test_air_energy_by_steps():
    p1, p0, v = 1.09e6, .0907e6, .114
    n, work, vol = 20000, 0.0, v
    end = v * (p1 / p0)**(1 / 1.4)
    dv = (end - v) / n
    for i in range(n):
        vol = v + (i + .5) * dv
        work += p1 * (v / vol)**1.4 * dv
    assert work == pytest.approx(si.air_energy(v, p1, p0), rel=1e-5)


def test_oxygen_by_steps():
    y, dt = .209, .001
    for _ in range(int(6.6 / dt)):
        y -= .010 / .957 * y * dt
    assert y == pytest.approx(si.oxygen(.209, .010, .957, 6.6), rel=1e-4)


def test_completion_by_enumeration():
    p, n = .9, 3
    whole = sum(p**sum(c) * (1 - p)**(n - sum(c)) for c in itertools.product((0, 1), repeat=n) if all(c))
    assert whole == pytest.approx(p**n)
