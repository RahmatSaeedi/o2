import math
import random

from ch08 import ch08_logic as G
from ch08 import ch08_loop as L
from ch08 import ch08_measure as M


def test_platinum_by_hand():
    assert math.isclose(M.resistance(100), 138.5055, abs_tol=1e-6)      # 100(1 + .39083 - .005775)
    for t in (0, 50, 134, 200):
        assert math.isclose(M.temperature(M.resistance(t)), t, abs_tol=1e-9)


def test_signal_ends():
    assert M.scale(4, 0, 200) == 0 and M.scale(20, 0, 200) == 200 and M.scale(12, 0, 200) == 100
    assert math.isclose(M.scale(M.current(134, 0, 200), 0, 200), 134)


def test_two_point_returns_the_points():
    assert math.isclose(M.two_point(.4, .4, 0, 122.2, 121.1), 0, abs_tol=1e-12)
    assert math.isclose(M.two_point(122.2, .4, 0, 122.2, 121.1), 121.1)


def test_lag_followed_in_small_steps():
    x, dt = 0.0, 0.001
    for i in range(60_000):                         # ramp 0.1 C/s for 60 s, tau 20 s
        x += (0.1 * i * dt - x) / 20 * dt
    assert abs((6.0 - x) - M.lag_on_ramp(60, .1, 20)) < 1e-3
    x, top = 0.0, 0.0
    for i in range(200_000):                        # wave, period 60 s
        x += (math.sin(2 * math.pi * i * .005 / 60) - x) / 20 * .005
        top = max(top, x) if i > 160_000 else 0.0
    assert abs(top - M.attenuation(60, 20)) < 2e-3


def test_budget_by_random_trials():
    """Second route: draw every error at random; the rule of squares is not used."""
    rng, each = random.Random(2), M.CALIBRATED
    draw = {"rect": lambda a: rng.uniform(-a, a), "2s": lambda a: rng.gauss(0, a / 2), "s": lambda a: rng.gauss(0, a)}
    sums = [sum(draw[k](a) for _, a, k in each) for _ in range(60_000)]
    u = M.combined(each)[1]
    assert abs(M.stats(sums)[1] - u) < 0.005
    inside = sum(abs(s) < 2 * u for s in sums) / len(sums)
    assert 0.94 < inside < 0.98


def test_level_and_orifice():
    assert math.isclose(M.level(9.80665, 1000), 1.0)
    assert math.isclose(M.orifice(25, .02, .05) / M.orifice(6.25, .02, .05), 2)


def test_rates_and_offset_against_the_program():
    s, b = L.simc(), L.UA * 109 / L.QMAX
    rows = L.run(L.PID(134, s["kc"], bias=b), 3000, lambda t: L.LOAD)
    assert abs((134 - rows[-1][1]) - L.LOAD / (s["kc"] * L.QMAX + L.UA)) < 0.01
    # stored heat equals heat in minus heat out over a whole cycle of the on-off controller
    d, u, period, _ = L.onoff_cycle(L.LOAD)
    assert d < L.HYST + L.rates()["down_open"] * 30 and u < L.HYST + L.rates()["up_open"] * 30


def test_step_size_does_not_matter():
    s, b = L.simc(), L.UA * 109 / L.QMAX
    a = [L.excursions(L.run(L.PID(134, s["kc"], s["ti"], bias=b), 1200, L.step, dt=dt))[0] for dt in (.1, .02)]
    assert abs(a[0] - a[1]) < 0.01


def test_moment_of_the_valve_makes_on_off_worse():
    steady = L.onoff_cycle(L.LOAD)[0], L.onoff_cycle(0.0)[1]
    worst = L.onoff_worst()
    assert steady[0] < worst[0] < steady[0] + .2 and steady[1] < worst[1] < steady[1] + .5


def test_sum_form_of_the_pid_equals_the_series_form():
    """K(1 + 1/(T s))(1 + t s) = Kc(1 + 1/(tau_I s) + tau_D s) at any s."""
    s = L.simc()
    for x in (0.001, 0.02, 0.3):
        series = s["kc2_series"] * (1 + 1 / (s["ti2_series"] * x)) * (1 + s["t2"] * x)
        assert math.isclose(series, s["kc2"] * (1 + 1 / (s["ti2"] * x) + s["td2"] * x))


def test_limit_gain_with_a_pure_delay():
    """Slope k' and delay 30 s: just below pi/2 the swing dies, just above it grows."""
    k, theta, dt = 0.1139, 30.0, 0.05
    for factor, grows in ((0.94, False), (1.06, True)):
        kc, n = factor * math.pi / 2 / k / theta, int(theta / dt)
        e = [1.0] * (n + 1)
        for _ in range(int(3000 / dt)):
            e.append(e[-1] - k * kc * e[-1 - n] * dt)
        early, late = max(map(abs, e[2400:7200])), max(map(abs, e[-4800:]))
        assert (late > early) == grows


def test_critical_damping_of_the_pi_rule():
    s = L.simc()
    b, c = s["k"] * s["kc"], s["k"] * s["kc"] / s["ti"]
    assert math.isclose(b * b, 4 * c)


def test_every_state_and_input():
    total, bad = G.examine(G.next_state)
    assert (total, bad) == (1536, [])
    # a program that trusts a failed sensor passes the weak lid rule and fails the strong one
    assert G.examine(G.trusting_next, G.trusting_outputs, weak=True)[1] == []
    assert len(G.examine(G.trusting_next, G.trusting_outputs)[1]) > 0
    i = dict.fromkeys(G.INPUTS, False) | {"level_ok": True, "lid_closed": True, "cooled": True}
    assert G.next_state("cool", i) == "cool" and not G.outputs("cool", i)["lid_free"]
    assert len(G.examine(G.faulty_next)[1]) == 12 and G.normal_cycle(G.faulty_next)[1] == []
    assert G.normal_cycle(G.next_state)[0] == ["ready", "heat", "hold", "cool", "done", "ready"]


def test_dead_share():
    assert abs(G.dead_share(.02, 1) - G.simulated_dead_share(.02, 1)) < 3e-4
    assert abs(G.dead_share(.02, 1) - .01) < 1e-4


def test_alarm_count_by_formula():
    p = 0.5 * math.erfc(0.5 / math.sqrt(2))
    counts = [G.alarms(137, 136.95, .1, 0, seed=s) for s in range(20)]
    assert abs(sum(counts) / 20 - 3600 * p * (1 - p)) < 15
