import math

from ch32 import ch32_logic as G
from ch32 import ch32_steam as S
from ch32 import ch32_times as T
from ch32 import ch32_water as W


def test_reserve_and_spacing_by_hand():
    # 300 kg x (721.02 - 684.22) kJ/kg / 2386.6 kJ/kg
    assert math.isclose(S.reserve(650), 300 * 36.80 / 2386.6, rel_tol=1e-3)
    assert math.isclose(S.spacing_endless(), 11.286 / (80 - 10.58) * 60, rel_tol=1e-3)
    assert math.isclose(S.spacing_burst(4, 650), ((45.145 - 4.626) / 1.157 - 14.5) / 3, rel_tol=2e-3)


def test_cycle_flow_carries_the_cycle_steam():
    dt = 0.01
    total = sum(S.chamber_flow(i * dt) * dt / 60 for i in range(int(56 / dt)))
    assert math.isclose(total, S.CYCLE_STEAM, rel_tol=2e-3)


def test_restart_limits():
    assert S.restart(wait=10)[1] > 650 > S.restart(wait=9)[1]
    assert S.restart(wait=0)[1] < 260                       # all together: the steam runs out
    assert S.spacing_burst(4, 650) < S.shortest_wait(step=0.2) <= 10
    a, b = S.restart(wait=10, dt=0.02)[1], S.restart(wait=10, dt=0.005)[1]
    assert abs(a - b) < 1.5                                  # step size does not matter


def test_neither_condition_is_enough_alone():
    assert S.restart(generators=1, wait=S.INTERVAL)[1] < 260         # interval without pressure
    assert S.restart(p_start=780, one_by_one=False)[1] < 260 # pressure without interval
    starts, low = S.restart(generators=1, wait=S.INTERVAL, p_start=780)[:2]
    assert len(starts) == 4 and low > S.P_HOLD
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    assert all(g > S.spacing_endless(1) for g in gaps)       # 23.0 min is a lower bound


def test_pressure_floor_leaves_the_supply_pressure():
    assert S.needed_at_generator(520) < 520 and S.needed_at_generator(480) > 480


def test_interval_is_idle_on_the_design_day():
    s = S.design_day(0)
    assert s == S.design_day(10) and min(b - a for a, b in zip(s, s[1:])) == 14


def test_tank_agrees_with_the_design_profile():
    for h in range(1, 25):                                   # chapter 30 keeps the hourly deficit
        assert abs(W.USABLE - W.level_at(h) - W.D("tank_deficit_profile")[h - 1]) < 2e-3
        assert abs(W.DIAL[h - 1] + W.RINSE[h - 1] + W.STEAM[h - 1] - W.D("permeate_hourly_demand")[h - 1]) < 2e-4


def test_washers_rule():
    r = {k: W.outage(13, k) for k in ("none", "level", "forecast")}
    assert r["none"]["empty"] < 19 < r["level"]["empty"] < 20 < r["forecast"]["empty"]
    left = next(x[1] for x in r["forecast"]["rows"] if x[0] >= 20)
    assert abs(left - W.MARGIN) < 0.01                       # exactly the margin is left


def test_watchdog_formula_against_counting():
    n = 10 ** 6
    assert math.isclose(T.count_runs(.2, 3, n), n * .2 ** 3 * .8, rel_tol=.05)


def test_longest_chain():
    d = T.earliest({"a": (5, []), "b": (3, ["a"]), "c": (9, []), "d": (1, ["b", "c"])})
    assert d == {"a": 5, "b": 8, "c": 9, "d": 10}
    assert T.longest_chain(T.morning(), "sterilizer tests")[1] == "generators hot"


def test_matrix_and_its_tests():
    full = {**G.RULES, **G.SERVICE, **G.LATER}
    assert not G.caught(G.MATRIX, G.cases_all(), full) and not G.coupled(G.MATRIX)
    single, normal = G.cases_single(), G.cases_normal()
    assert all(G.caught(m, single, full) for _, m in G.dropped())
    assert not any(G.caught(m, normal, full) for _, m in G.dropped())
    pairs = G.cases_pairs()
    for i, a in enumerate(G.SIGNALS):                        # really covers every pair of values
        for b in G.SIGNALS[i + 1:]:
            assert len(set(zip(pairs[a].tolist(), pairs[b].tolist()))) == 4


def test_a_lost_signal_never_switches_anything_on():
    good = G.cases_all()
    before = G.outputs(good)
    for x in G.SIGNALS:
        after = G.outputs({**good, x: good[x] & False})
        assert not any((after[k] & ~before[k]).any() for k in before)


def test_first_pass_quality_leaves_the_stations_open():
    s = {k: v[:1] for k, v in G.cases_normal().items()}
    o = G.outputs({**s, "first_pass_quality": s["net"] & False})
    assert o["stations"][0] and not o["to_tank"][0]


def test_no_interval_keeps_650_with_one_generator():
    assert S.restart(n=1, generators=1)[1] < 650
    need = S.CYCLE_STEAM - (S.CAP - S.BASE) / 60 * 14.5
    assert S.reserve(650, 1) < need < S.reserve(520, 1)


def test_the_rule_moves_starts_only_on_the_revised_design_day():
    from ch32 import ch32_revised as V
    assert V.design_day(4, 56, 14) == (14, 54, 0)
    gap, starts, late = V.design_day(5, V.R("sterilizer_occupied_time"), 14)
    assert gap < 14 and 0 < late < starts == 54
    assert V.design_day(5, V.R("sterilizer_occupied_time"), gap)[2] == 0      # a rule at the free gap moves nothing


def test_the_same_rule_works_with_the_revised_cycle():
    from ch32 import ch32_revised as V
    first = V.S.chamber_flow(13)
    total = sum(V.chamber_flow(i / 100) for i in range(2500)) / 6000
    assert abs(total - V.R("steam_per_cycle_chamber")) < 0.01            # the profile holds the published mass
    assert abs(V.chamber_flow(3) + V.chamber_flow(15) + 5 * V.JACKET - V.R("steam_peak_instant_machines")) < 0.1
    starts, low, _, _ = V.restart(4, generators=1, wait=14, p_start=S.P_START, hours=4, dt=0.02)
    assert len(starts) == 4 and starts[1] > 23 and low > S.P_HOLD
    assert V.S.chamber_flow(13) == first == S.chamber_flow(13)                                   # the first cycle is untouched
