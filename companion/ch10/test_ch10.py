"""Chapter 10: every formula against a hand value or a second route."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch10_lag as lag  # noqa: E402
import ch10_lethality as le  # noqa: E402
import ch10_population as po  # noqa: E402


def test_hand_values():
    assert le.survivors(1000, 4.5, 1.5) == __import__("pytest").approx(1)
    assert abs(le.lethal_rate(131.1) - 10) < 1e-9
    assert abs(le.lethal_rate(134) - 10 ** 1.29) < 1e-9


def test_survivor_curve_from_single_deaths():
    """Spores killed one at a time, with no use of the exponential law for the group."""
    rng = random.Random(1)
    mean = sum(po.one_by_one(1000, 1.5, 3.0, 0.02, rng) for _ in range(20)) / 20
    assert abs(mean - 10) < 2.2


def test_poisson_from_single_deaths():
    rng = random.Random(2)
    zero = sum(all(rng.random() > 1e-3 for _ in range(1000)) for _ in range(3000)) / 3000
    assert abs(zero - math.exp(-1)) < 0.03


def test_source_table_shtm():
    """Lethality factors printed in SHTM 2010 part 5, table A1, and its 105 C remark."""
    assert abs(le.lethal_rate(121.5, ref=121.1) - 1.096) < 6e-4
    assert abs(1 / le.lethal_rate(105, ref=121) - 40) < 0.5


def test_exact_ramp_against_steps():
    n = 20000
    steps = sum(le.lethal_rate(100 + 9 * (i + .5) / n) * 3 / n for i in range(n))
    assert abs(le.ramp(0, 100, 3, 109) - steps) < 1e-7


def test_lag_exact_against_steps():
    for tau, t in ((1.5, 3.5), (0.5, 3.5), (2, 12)):
        assert abs(lag.f0_exact(t, tau=tau) / lag.f0_steps(t, tau=tau) - 1) < 1e-4


def test_long_hold_formula():
    t = 20
    assert abs(lag.f0_exact(t) - le.lethal_rate(134) * (t - lag.delay())) < 1e-2


def test_death_equation_step_by_step():
    """dN/dt = -k(T) N on the body, against F0/D."""
    n, dt = 1e3, 1e-4
    for i in range(35000):
        d = le.D_REF / le.lethal_rate(lag.body((i + .5) * dt))
        n -= n * le.LN10 / d * dt
    assert abs(n / le.survivors(1e3, lag.f0_exact(3.5), le.D_REF) - 1) < 0.01


def test_arrhenius_is_tangent():
    e = le.activation_energy()
    for t in (105, 134):
        assert le.arrhenius_rate(t, e) < le.lethal_rate(t)
    slope = math.log10(le.arrhenius_rate(121.2, e) / le.arrhenius_rate(121.0, e)) / 0.2
    assert abs(1 / slope - 10) < 0.01


def test_mixture_and_cluster_limits():
    assert abs(po.mixture(32) - 1e-6) < 1e-9
    assert abs(po.clusters(8) / (10 * 1e6 * 1e-8) - 1) < 1e-3


def test_negative_indicator():
    """A smaller F0 makes a negative result less likely than 5 %."""
    from ch10_answers import f0_shown
    limit = f0_shown(1e5, 1.5)
    assert abs(limit - 1.5 * math.log10(1e5 / math.log(20))) < 1e-9
    assert math.exp(-le.survivors(1e5, limit - 0.1, 1.5)) < 0.05 < math.exp(-le.survivors(1e5, limit + 0.1, 1.5))


def test_interval_of_d_by_simulation():
    """At the upper end of the interval, 8 or more units of 20 are rarely without growth."""
    from ch10_answers import d_interval
    low, high = d_interval(2.6e6, 12, 8, 20)
    rng = random.Random(3)
    p = [math.exp(-le.survivors(2.6e6, 12, x)) for x in (low, high)]
    counts = [[sum(rng.random() < q for _ in range(20)) for _ in range(20000)] for q in p]
    assert abs(sum(c <= 8 for c in counts[0]) / 20000 - 0.025) < 0.005
    assert abs(sum(c >= 8 for c in counts[1]) / 20000 - 0.025) < 0.005


def test_d_from_negatives_returns_the_fraction():
    left, d = le.d_from_negatives(2.6e6, 12, 8, 20)
    assert abs(math.exp(-le.survivors(2.6e6, 12, d)) - 0.4) < 1e-9
