"""Chapter 2: every result against a hand calculation or a second route."""
import math

import ch02_answers as a
import ch02_boiler as b
import ch02_methods as m
from steam import saturated


def near(x, y, tol):
    assert abs(x - y) <= tol, (x, y)


def test_steam_flow_by_hand():
    near(b.steam_flow(12, 400, 0, 2675.6, 419.1), 19.14, 0.01)         # the leaflet
    near(b.steam_flow(12, 390, 0.47, 2723.4, 63.0), 10.9375 * 3600 / 2660.4, 1e-9)
    near(b.steam_flow(12, 400, 12, 2723.4, 63.0), 0, 1e-12)            # all heat lost


def test_propagation_against_hand_slopes_and_draws():
    y, u, parts = b.propagate(b.steam_flow, b.INPUTS)
    k = 3600 / 2660.4
    hand = {"label": k * (390 / 400) ** 2 * b.INPUTS["label"][1], "volt": k * 2 * 12 * 390 / 400 ** 2 * 3,
            "loss": -k * 0.05, "h_steam": -y / 2660.4, "h_feed": y / 2660.4 * 8.4}
    for name, v in hand.items():
        near(parts[name], v, 1e-4)
    s = b.sample(b.steam_flow, b.INPUTS, n=40_000, seed=7)
    mean = sum(s) / len(s)
    near(math.sqrt(sum((x - mean) ** 2 for x in s) / len(s)), u, 0.01)


def test_voltage_uncertainty():
    v = [388, 393, 387, 391, 391]
    mean = sum(v) / 5
    s = math.sqrt(sum((x - mean) ** 2 for x in v) / 4)
    assert mean == 390
    near(math.hypot(s, 3 / math.sqrt(3)), 3.0, 1e-9)


def test_cooling_in_time_steps():
    tau, loss, line = b.cooling()
    t = m.euler(lambda y: -(y - 20) / tau, 132.5, 1.0, 20_000)
    near(t, 121.0, 1e-3)
    assert line < loss


def test_warm_up_in_time_steps():
    power = 12 * (390 / 400) ** 2
    cap, ua, _, ideal, real = b.warm_up(power)
    near(m.euler(lambda y: (power - ua * (y - 20)) / cap, 15.0, real * 60, 20_000), 132.5, 0.01)
    assert real > ideal


def test_roots_agree():
    r = m.fixed_point(m.good, 0.15, 40)[-1]
    f = lambda x: m.volume(x) - m.V_VESSEL                              # noqa: E731
    near(m.bisect(f, 0.14, 0.15, 40)[-1][2], r, 1e-9)
    near(m.volume(r), 0.040, 1e-9)
    assert m.fixed_point(m.bad, 0.15, 3)[-1] < 0


def test_interpolation_error_formula():
    f, x0, x1 = (lambda x: 3 + 2 * x - 0.5 * x * x), 1.0, 5.0            # f'' = -1
    for x in (1.7, 3.0, 4.4):
        near(f(x) - b.interpolate(x, x0, f(x0), x1, f(x1)), -0.5 * (x - x0) * (x - x1), 1e-12)
    lo, hi = saturated(p=250), saturated(p=300)
    assert 0.09 < saturated(p=275).t - (lo.t + hi.t) / 2 < 0.14


def test_trapezoid_error_sign_and_size():
    y = [math.sin(math.pi * i / 10) for i in range(11)]
    exact, got = 2 / math.pi * 10, m.trapezoid(range(11), y)
    assert got < exact
    near(m.trapezoid(m.FLOW_T, m.FLOW_Y), 800, 1e-9)


def test_drain_in_time_steps():
    t = m.drain_time(0.2, 1e-4, 0.5)
    h, n = 0.5, 200_000
    for _ in range(n):
        h = max(0.0, h - 1e-4 * math.sqrt(2 * m.G * h) / 0.2 * t / n)
    near(h, 0, 1e-4)


def test_feed_temperature():
    t, flow, u = a.feed_temperature_for_lower_limit()
    near(flow - 2 * u, 15.0, 1e-4)
    near(t, 54.6, 0.1)


def test_hour_mean_and_share_of_moments_by_hand():
    uv, um, _, draws = b.hour_mean()
    near(uv, math.sqrt(6 / 5 + 3), 1e-9)
    y, _, parts = b.propagate(b.steam_flow, b.INPUTS)
    rest = sum(v * v for k, v in parts.items() if k != "volt")
    near(um, math.sqrt(rest + (parts["volt"] / 3 * uv) ** 2), 1e-3)
    assert 0.26 < draws < 0.32
    flow, volt, share = b.share_of_moments(12.0)
    near(flow, y, 1e-9)
    near(b.steam_flow(12.0, volt, 0.47, 2723.4, 63.0), 15.0, 1e-9)
    assert b.share_of_moments(11.64)[2] < 0.01 < share < 0.9 < 1.01 * b.share_of_moments(12.36)[2]


def test_lethal_exact_in_small_steps():
    temps = [111.1, 118.1, 121.1, 121.1, 121.1, 118.1, 111.1]
    n, area = 1000, 0.0
    for p, q in zip(temps, temps[1:]):
        for i in range(n):
            area += 10 ** ((p + (q - p) * (i + 0.5) / n - 121.1) / 10) / n
    near(m.lethal_exact(temps), area, 1e-5)
    assert m.trapezoid(range(7), [10 ** ((t - 121.1) / 10) for t in temps]) > area


def test_tank_extremes_by_hand():
    low, high = m.storage(m.FLOW_T, m.FLOW_Y, 10)
    near(low[0], 7.5, 1e-9)
    near(low[1], -22.5, 1e-9)                   # triangle 7.5 min x 6 L/min / 2
    near(high[1], 200 + 0.5 * (10 / 9) * 1 + 10 * (1 + 8) / 2, 1e-9)      # back from the end
