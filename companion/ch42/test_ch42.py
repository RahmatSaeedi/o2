"""Chapter 42 against hand calculations and second routes (counting, random trials, polyfit)."""
import math
import os
import random
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch42_leak as K  # noqa: E402
import ch42_membrane as M  # noqa: E402
import ch42_programme as G  # noqa: E402
import ch42_replace as P  # noqa: E402


def test_air_flow_and_hole_by_hand():
    m = K.air_flow(0.13, 0.95691, 134)
    assert m == pytest.approx(130 / 60 * 0.95691 / (287.05 * 407.15), rel=1e-3)
    d, psi = K.hole(m, 90.75, 22)
    area = math.pi / 4 * d ** 2
    # second route: sonic velocity and density in the throat
    t0, g, r = 295.15, 1.4, 287.05
    t = t0 * 2 / (g + 1)
    rho = 90750 * (2 / (g + 1)) ** (g / (g - 1)) / (r * t)
    assert rho * math.sqrt(g * r * t) * area == pytest.approx(m, rel=1e-3)


def test_line_against_polyfit():
    pts = K.readings()[30:]
    f = K.line(pts)
    g, r0 = np.polyfit(*zip(*pts), 1)
    assert f["g"] == pytest.approx(g) and f["rm"] - f["g"] * f["tm"] == pytest.approx(r0)
    assert K.first_day(f, K.LIMIT, False) == pytest.approx((0.13 - r0) / g, abs=0.02)


def test_prediction_band_covers_new_readings():
    """Random trials with a known line: about 95 % of new readings fall in the band."""
    rng, hit, n = random.Random(1), 0, 3000
    for _ in range(n):
        f = K.line([(t, 0.04 + 0.002 * t + rng.gauss(0, 0.005)) for t in range(1, 21)])
        c = f["rm"] + f["g"] * (31 - f["tm"])
        h = K.T18 * f["s"] * math.sqrt(1 + 1 / 20 + (31 - f["tm"]) ** 2 / f["stt"])
        hit += abs(0.04 + 0.002 * 31 + rng.gauss(0, 0.005) - c) < h
    assert hit / n == pytest.approx(0.95, abs=0.015)


def test_best_replacement_time():
    t = P.best()
    assert t == pytest.approx(18 * 0.1 ** (1 / 3))
    assert all(P.cost_rate(t) < P.cost_rate(t * k) for k in (0.9, 1.1))
    assert P.cost_rate(24, 1.0) < P.cost_rate(12, 1.0) < P.cost_rate(6, 1.0)      # constant rate: never


def test_expected_failures_minimal_repair():
    """Thinning: failures of a rate k t^(k-1)/s^k in (0, t) number (t/s)^k on average."""
    rng, count, trials, t, s = random.Random(2), 0, 4000, 12.0, 18.0
    top = 3 * t ** 2 / s ** 3
    for _ in range(trials):
        x = 0.0
        while True:
            x += rng.expovariate(top)
            if x > t:
                break
            count += rng.random() < (x / t) ** 2
    assert count / trials == pytest.approx((t / s) ** 3, rel=0.08)


def test_hidden_failure_by_trials():
    rng, lost, n = random.Random(3), 0.0, 40000
    for _ in range(n):
        lost += max(720 - rng.expovariate(1 / 4000), 0) / 720
    assert lost / n == pytest.approx(P.unavailable(1 / 4000, 720), rel=0.05)
    b = P.best_test(1 / 4000, 1)
    loss = lambda x: x / 8000 + 1 / x                                       # noqa: E731
    assert loss(b) < min(loss(0.9 * b), loss(1.1 * b))


def test_membrane_two_seasons_give_one_permeability():
    w = M.permeability(M.D("first_pass_feed_pressure_winter"), 10)
    s = M.permeability(M.D("first_pass_feed_pressure_summer"), 26)
    assert w == pytest.approx(s, rel=0.03)                                  # pressures differ by 60 %
    assert w / M.D("membrane_water_permeability") == pytest.approx(M.D("membrane_water_ageing"), rel=0.08)
    assert M.permeability(M.pressure(0.8, 15), 15) == pytest.approx(0.8 * M.D("membrane_water_permeability"))


def test_counts_and_stock():
    assert G.at_most(5, 100 * 0.1) == pytest.approx(0.0671, abs=1e-4)
    m = 10 * 90 / 365
    assert G.stock(m) == 5 and G.at_most(4, m) < 0.95 <= G.at_most(5, m)
    assert G.upper_share(12) == pytest.approx(0.221, abs=1e-3)
    assert (1 - G.upper_share(12)) ** 12 == pytest.approx(0.05)


def test_four_of_five():
    a = 0.94
    assert G.at_least(4, 5, a) == pytest.approx(5 * a ** 4 * (1 - a) + a ** 5)


def test_work_hours_by_hand():
    total = sum(k * h * n for _, k, h, n in G.TASKS)
    assert total == pytest.approx(590 + 111 + 192 + 68 + 96 + 60)


def test_examples():
    import ch42_examples as X
    f = K.line(X.WEEKS)
    assert f["g"] == pytest.approx(0.30) and f["s"] == pytest.approx(math.sqrt(0.30 / 6))
    c, h = X.band(f, 17, X.T6)
    assert c + h == pytest.approx(20.0, abs=0.05)


def test_day_61_is_the_latest_day():
    """Exact for one morning: the predictive distribution is Student t with 18 degrees of freedom."""
    from scipy import stats
    f = K.line(K.readings()[30:])
    r, act = K.futures(f, 0.1122, 66)
    c, h = K.predict(f, 66)
    exact = stats.t.sf((K.LIMIT - c) / (h / K.T18), 18)
    assert (r[:, -1] > K.LIMIT).mean() == pytest.approx(exact, abs=0.005) and exact == pytest.approx(0.39, abs=0.01)
    assert act[60] == pytest.approx(0.74, abs=0.02) and act[58] == pytest.approx(0.39, abs=0.02)


def test_age_replacement_gives_nearly_the_same_interval():
    best = min((x / 10 for x in range(50, 150)), key=lambda x: P.age_cost(x, steps=300))
    assert best == pytest.approx(9.0, abs=0.15)
    assert P.age_cost(12) / P.age_cost(best) == pytest.approx(1.08, abs=0.01)
    # short intervals: both models agree
    assert P.age_cost(3) == pytest.approx(P.cost_rate(3), rel=0.01)


def test_samples_and_shelf():
    assert G.interval(10, 7) == pytest.approx(2) and G.interval(10, 2) == pytest.approx(7) and G.interval(5, 7) == pytest.approx(-3)
    assert 40 * 2 ** (25 / 10) == pytest.approx(10 * 2 ** 4.5)              # day 20 accepted, day 45 far above
    rng, empty, n, m = random.Random(5), 0, 60000, 10 * 90 / 365
    out, t = [], 0.0                                                        # one-for-one orders, five gaskets
    for _ in range(n):
        t += rng.expovariate(10 / 365)
        out = [x for x in out if x > t - 90]
        empty += len(out) >= 5
        out.append(t)
    assert empty / n == pytest.approx(1 - G.at_most(4, m), abs=0.01)
    assert G.at_least(4, 5, 6000 / 6096) == pytest.approx(G.at_least(4, 5, 1500 / 1524))


def test_days_out_and_revised_need():
    from bookdata import read
    assert G.days_out("sterilizer") == pytest.approx((78 + 24 + 16) / 16)
    assert G.days_out("sterilizer") < read("revised_steam", "maintenance_days_per_machine")
    # ratio of occupied times here, whole-day model of chapters 19 and 20 there
    assert G.revised_need() == pytest.approx(read("revised_steam", "sterilizers_needed_design_day"), abs=0.01)
