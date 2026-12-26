import math
import random

from ch33 import ch33_model as M
from ch33 import ch33_simulate as S


def test_project_values_reproduced():
    for k in M.GROUPS:
        assert math.isclose(1 - M.q_group(k), M.d(k + "_group_availability"), rel_tol=1e-5)
    assert math.isclose(1 - M.chain(map(M.q_group, M.STERILE)), M.d("sterile_service_availability"), rel_tol=1e-5)
    assert math.isclose(1 - M.chain(map(M.q_group, M.DIALYSIS)), M.d("dialysis_water_availability"), rel_tol=1e-5)


def test_binomial_by_hand():
    u = 0.1
    assert math.isclose(M.at_least(1, 2, u), u ** 2)
    assert math.isclose(M.at_least(2, 2, u), 2 * u - u ** 2)
    assert math.isclose(M.at_least(2, 3, u), 3 * u ** 2 - 2 * u ** 3)
    assert math.isclose(sum(math.comb(5, j) * u ** j * (1 - u) ** (5 - j) for j in range(6)), 1)


def test_common_share_limits():
    assert math.isclose(M.group(1, 2, .01, 0), 1e-4)
    assert math.isclose(M.group(1, 2, .01, 1), .01)
    assert M.group(1, 9, .01, .05) > .05 * .01 * .999999


def test_simulation_agrees_with_binomial():
    r, h = random.Random(1), 8e7
    for k in ("sterilizer", "first_pass", "pretreatment"):
        assert math.isclose(S.total(S.group_outages(r, k, h)) / h, M.q_group(k), rel_tol=.10)


def test_standby_formula_small_interval():
    q = S.pair_with_checks(random.Random(2), 2500, 24, 24, 3e7)
    assert math.isclose(q, M.standby(2500, 24, 24), rel_tol=.1)
    assert math.isclose(M.standby(2500, 24, 0), (24 / 2500) ** 2)


def test_uncovered_is_the_integral():
    dt, tr, c = .001, 8., 5.
    assert math.isclose(sum(math.exp(-(c + (i + .5) * dt) / tr) * dt for i in range(200000)), M.uncovered(tr, c), rel_tol=1e-6)


def test_cover_by_hand():
    use, v, h = M.demand(), M.levels()[14], 14
    t = M.cover()[14]
    for k in range(int(t)):
        v -= use[h + k]
    assert 0 < v < use[h + int(t)] and math.isclose(v / use[h + int(t)], t - int(t))


def test_tank_simulation():
    r, h = random.Random(5), 3e7
    s = S.union([S.group_outages(r, k, h) for k in ("first_pass", "pretreatment")], h)
    w = M.dialysis_hours(M.project())
    assert math.isclose(S.tank_dry(s, h) / h * M.YEAR, w["first_pass"] + w["pretreatment"], rel_tol=.12)


def test_shared_stage():
    assert math.isclose(M.both([.1], [.2], [0]), .02)
    assert math.isclose(M.both([0], [0], [.3]), .3)


def test_repair_time_with_parts():
    a = 0.3456
    assert math.isclose(M.repair_time(0, 24, .3, 1440, a), 24 + .3 * 1440)              # no part: the whole delivery time
    assert math.isclose(M.waiting(2, a), a - 2 + 2 * math.exp(-a) + a * math.exp(-a))   # by hand
    assert math.isclose(M.waiting(2, a), sum((j - 2) * M.poisson(j, a) for j in range(3, 40)), rel_tol=1e-9)


def test_wait_against_one_shelf():
    """Failures at a constant rate, one shelf: the mean wait found by following every part."""
    import heapq
    r, s, lead, rate = random.Random(4), 1, 1440., 2 * .3 / 2500
    shelf, t, wait, n = [0.] * s, 0., 0., 200000
    for _ in range(n):
        t += r.expovariate(rate)
        heapq.heappush(shelf, t + lead)
        wait += max(0., heapq.heappop(shelf) - t)
    a = rate * lead
    assert math.isclose(wait / n, lead * M.waiting(s, a) / a, rel_tol=.03)
