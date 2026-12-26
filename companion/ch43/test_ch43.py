import math
import random

import pytest

import steam
from bookdata import read
from ch43 import ch43_plant as P
from ch43 import ch43_steam as S


def test_masses_repeat_the_design():
    want = read("design", "steam_pulse_masses") + [read("design", "steam_heating_mass")]
    assert S.masses() == pytest.approx(want, rel=1e-3)


def test_slow_cycle_by_hand():
    t = S.phase_times(S.masses(), S.restricted_flow())
    assert t[3] == pytest.approx(8, rel=1e-3)
    assert t[0] == pytest.approx(3.5357 / 4.552 * 8, rel=1e-3)
    assert sum(t) - 9.5 == pytest.approx(10.33, abs=0.02)


def test_flow_through_the_openings_is_the_same():
    q = S.restricted_flow()
    for p in (10, 150, 304.2):
        p1, p2, p3 = S.flow_test(p)
        assert p1 > p2 > p3 >= p
        assert p2 / p1 < S.R_CRIT                      # strainer stays critical: flow constant
        assert S.C_REDUCER * p2 * S.psi(p3 / p2) == pytest.approx(q, rel=1e-6)


def test_critical_flux_against_ideal_gas_formula():
    """Second route: the ideal-gas formula with exponent 1.135; differs by the real expansion."""
    k, s = 1.135, steam.saturated(p=796)
    g = math.sqrt(k * 796e3 / s.vg * (2 / (k + 1)) ** ((k + 1) / (k - 1)))
    assert S.critical_flux(796)[0] == pytest.approx(g, rel=0.02)


def test_belief_by_counting():
    rng, seen = random.Random(1), [0, 0, 0]
    for _ in range(200_000):
        u = rng.random()
        k = 0 if u < 0.6 else 1 if u < 0.9 else 2
        seen[k] += rng.random() < S.LOW_BEFORE[k]
    got = [x / sum(seen) for x in seen]
    assert got == pytest.approx(S.update(S.PRIOR, S.LOW_BEFORE), abs=0.01)


def test_best_order_by_trying_all():
    from itertools import permutations
    rng = random.Random(3)
    for _ in range(50):
        w = [rng.random() for _ in range(5)]
        p, c = [x / sum(w) for x in w], [rng.uniform(1, 100) for _ in range(5)]
        best = min(S.expected_time(p, c, o) for o in permutations(range(5)))
        rule = sorted(range(5), key=lambda i: -p[i] / c[i])
        assert S.expected_time(p, c, rule) == pytest.approx(best)


def test_pair():
    r = S.pair()
    assert r["air"] == pytest.approx(304.2 - steam.p_sat(132), rel=1e-3)
    assert r["second_air"] > r["second_shift"]


def test_drying_limit_near_the_ratio_of_temperatures():
    for p in (10, 30):
        assert S.drying(p)[2] == pytest.approx((134 - steam.t_sat(p)) / 112, rel=0.03)


def test_healthy_train_repeats_the_design():
    r = P.run(10.0)
    assert r["pressure"] == pytest.approx(read("design", "first_pass_feed_pressure_winter"), rel=1e-3)
    assert r["tds"] == pytest.approx(read("design", "first_pass_permeate_tds_winter"), rel=2e-3)
    a, b, _ = P.normal(r, 10.0)                        # simple formula against the known element state
    assert a == pytest.approx(0.8 * read("design", "membrane_water_permeability"), rel=0.03)
    assert b == pytest.approx(1.5 * read("design", "membrane_salt_permeability"), rel=0.15)


def test_leak_is_found_from_salt():
    r, L = P.run(10.0), P.run(10.0, leak=0.04)
    assert P.leak_from_salt(1.2, L["tds"], r["tds"], L["rows"][1]["feed"]) == pytest.approx(0.04, rel=0.03)


def test_storage_against_the_design_reserve():
    assert P.storage() * 150 == pytest.approx(read("design", "generator_flash_reserve"), rel=0.08)


def test_trace_keeps_the_steam_balance():
    """One start: steam delivered = steam made + steam from storage, checked where heaters never stop."""
    tr = [x for x in P.trace([0], minutes=4) if 2.6 < x[0] < 3.9]
    slope = (tr[-1][1] - tr[0][1]) / (tr[-1][0] - tr[0][0])
    base = read("design", "steam_line_condensate") + 4 * read("design", "jacket_steam_flow")
    by_hand = (80 - base - read("design", "steam_pulse_masses")[0] * 40) / 60 / P.storage()
    assert slope == pytest.approx(by_hand, rel=0.05)


def test_index_rises_with_the_logarithm_of_hardness():
    assert P.index(100) - P.index(10) == pytest.approx(1, abs=1e-9)
    assert P.index(read("design", "raw_hardness")) == pytest.approx(
        read("design", "concentrate_langelier_without_softener"), abs=1e-3)


def test_salt_passage_two_routes():
    """Ratio B/A against the definition of the maker: permeate salinity moved to the first driving pressure."""
    ref = P.run(10.0)
    a0, b0, n0 = P.normal(ref, 10.0)
    for _, t, state in P.cases()[2:]:
        r = P.run(t, **state)
        a, b, n = P.normal(r, t)
        assert (b / b0) / (a / a0) == pytest.approx(r["tds"] / ref["tds"] * n / n0, rel=0.03)


def test_drain_between_the_two_evenings():
    d = P.drain()
    steady = d["backwash"] + d["pumps"] + d["concentrate"]
    assert steady < P.fullest(0.1, 0.01)[0] < steady + d["cooling"]


def test_generator_salt_by_small_steps():
    tau, days = P.days_to_limit(286, 887)
    c, t = 286.0, 0.0
    while c < 500:
        c, t = c + (887 - c) / tau * 0.001, t + 0.001
    assert t == pytest.approx(days, rel=0.01)


def test_ellipse_against_the_steam_table():
    for r in (0.7, 0.8, 0.9, 0.95):
        assert S.psi(r) == pytest.approx(S.share_of_critical(400, r), rel=0.04)
