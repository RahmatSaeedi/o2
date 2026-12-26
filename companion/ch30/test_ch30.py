import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import ch30_loop as L
import ch30_tank as T
import ch30_water as W

d, P = T.d, T.plant()


def near(a, b, rel=1e-3):
    return math.isclose(a, b, rel_tol=rel, abs_tol=1e-4)


def test_project_values_are_reproduced():
    assert near(sum(P["rinse"]), d("rinse_water_design_day"))
    for mine, key in ((P["rinse"], "rinse_hourly_profile"), (P["makeup"], "makeup_hourly_profile"),
                      (P["use"], "permeate_hourly_demand"), (P["deficit"], "tank_deficit_profile")):
        assert all(near(a, b) for a, b in zip(mine, d(key)))
    for mine, key in ((P["balance"], "tank_balancing_volume"), (P["reserve"], "tank_reserve_volume"),
                      (P["nominal"], "permeate_tank_volume"), (P["residence"], "tank_turnover_time")):
        assert near(mine, d(key))
    lo = L.loop()
    for mine, key in (("dia", "inside_diameter"), ("back", "return_flow"), ("supply", "flow"), ("u", "velocity"),
                      ("volume", "volume")):
        assert near(lo[mine], d("rinse_loop_" + key))
    for mine, key in (("dp", "friction"), ("head", "pump_head"), ("power", "pump_power")):
        assert near(lo[mine], d("rinse_loop_" + key), 2e-3)              # own viscosity (IAPWS), not Vogel


def test_revised_day_keeps_the_tank():
    from bookdata import read
    use = T.revised_days(read("revised_water", "permeate_design_day"), read("revised_water", "second_pass_run_hours"))["whole"]
    b, r = max(T.deficits(use, 1.2)), T.reserve(use, 4)
    assert near(b, 1.870, 2e-3) and near(r, 5.937, 2e-3) and T.nominal(b, r, .85) == 10
    assert near(min(T.autonomy(use, 1.2, 8.5, h) for h in range(24)), 5.54, 2e-3)
    assert near(min(T.autonomy(use, 1.2, 4.25, h) for h in range(24)), 1.98, 3e-3)


def test_low_and_high_cases_with_the_design_programs():
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "design"))
    import design_all
    for case in ("low", "high"):
        b = design_all.design(scenario=case)
        x = T.deficits(b["permeate_hourly_demand"], b["first_pass_permeate_flow"])
        assert T.nominal(max(x), T.reserve(b["permeate_hourly_demand"], 4), .85) == d(f"permeate_tank_volume_{case}")


def test_clinic_by_hand():
    use = [0.1] * 6 + [1.0] * 6 + [0.6] * 6 + [0.2] * 6
    x = T.deficits(use, 0.5)
    assert near(x[11], 3.0) and near(x[17], 3.6) and x[5] == 0 and near(max(x), 3.6) and near(T.reserve(use, 3), 3.0)
    assert T.nominal(3.6, 3.0, .85) == 8 and near(T.true_worst(use, .5, 3)[0], 5.1)


def test_two_routes_to_the_balancing_volume():
    rng = random.Random(3)
    for _ in range(50):
        use = [rng.random() for _ in range(24)]
        q = sum(use) / 24 * 1.1
        assert math.isclose(max(T.deficits(use, q)), T.rippl(use, q), abs_tol=1e-9)


def test_autonomy_followed_in_minutes():
    for start in (2, 9, 14, 17):
        level, minute = 8.5 - P["deficit"][start - 1], 0
        while level > 0:
            level -= P["use"][(start + minute // 60) % 24] / 60
            minute += 1
        assert abs(minute / 60 - T.autonomy(P["use"], P["q1"], 8.5, start)) < 0.02


def test_loop_basics():
    u, re, f, dp, tau = L.line(4.0545, 34.8, 120, 15)
    assert near(tau * 4 * 120 / 0.0348 / 1000, dp)                       # force balance on the water
    from ch06.ch06_flow import friction
    assert abs(friction(re, 1.5e-6 / .0348) / f - 1) < 0.02               # Colebrook against Swamee and Jain
    p = L.Pump()
    assert near(p.head(4.0545), 25.983)
    q, _, user = L.fixed_speed()
    back = L.line(d("rinse_loop_return_flow"), 34.8, 60, 15)[3]
    assert abs(p.head(q) - L.head(user + L.line(q, 34.8, 60, 15)[3])) < 1e-2
    assert abs(user - (200 - back + L.line(q, 34.8, 60, 15)[3])) < 1e-3    # the valve holds 191.8 kPa before itself
    assert abs(L.steel_mass(120) - 7980 * 120 * math.pi * 0.0348 * 1.05 * 0.00165) < 1     # mean circumference x wall


def test_warm_up_in_small_steps():
    t, dt = 15.0, 1.0
    n = 0
    while t < 80:
        t += dt * (12000 - 40.7 * (t - 22)) / 567e3
        n += 1
    assert abs(n - L.warm_up(12000, 567e3, 40.7, 15, 80, 22)) < 5


def test_tank_count_two_routes():
    g = W.rate(24)
    for kill in (0, 0.24):
        assert near(W.follow(1, 0.02, 9.89, g, kill, 400), W.steady_count(1, 0.02, 9.89, g, kill))
    assert W.steady_count(1, 0, 19.8, W.rate(12)) is None


def test_return_of_the_second_pass():
    s, c2 = d("first_pass_permeate_tds"), d("second_pass_permeate_tds")
    lam, q1 = c2 / s, P["q1"]
    # chapter 31 finds 16.95 mg/L with its own program from the flows of the daytime (1.20 in, 0.83 back)
    assert near(W.salt_steady(s, 8.5 / q1, W.return_rate(1.55 - 0.72, 8.5, lam)), 16.95, 2e-3)
    # salt that enters and leaves in a day, from the hourly march, not from the mean formula
    c = T.followed(P, s, passed=lam)
    out = sum((u + (1 - lam) * b) * x for u, b, x in zip(P["use"], P["surplus"], c))
    assert near(out, s * sum(P["use"]), 5e-3)
    # mean formula against the march; the step against small steps
    assert near(sum(c) / 24, W.salt_steady(s, P["residence"], W.return_rate(sum(P["surplus"]) / 24, 8.5, lam)), 0.02)
    k, x = 0.088, 0.0
    for _ in range(10000):
        x += 1e-3 * ((1 - x) / 9.89 - k * x)
    assert near(x, W.salt_step(10, 9.89, k), 1e-3)
    assert W.steady_count(1, 0, 19.78, W.rate(12)) is None
    assert near(W.steady_count(1, 0, 19.78, W.rate(12), W.return_rate(18.98 / 24, 17.0)), 1.29, 0.01)
    # without any removal by the second pass the tank tends to the water that enters
    assert near(T.followed(P, 1.0, passed=1.0)[5], 1.0)


def test_dead_leg():
    b = W.Branch(0.0475, 0.0015)
    assert near(b.with_cap(0.09), b.transient(0.09, 1500), 0.01)          # long time -> steady formula
    h = 1e-5                                                              # the profile solves the fin equation
    prof = lambda x: math.cosh(b.m * (0.1 - x))                            # noqa: E731
    second = (prof(0.05 + h) - 2 * prof(0.05) + prof(0.05 - h)) / h ** 2
    assert abs(second / (b.m ** 2 * prof(0.05)) - 1) < 1e-3
    worst = max(abs(21 + 57 * b.with_cap((n - x) * .05) - W.MEASURED[n][u]) for n in (6, 4) for u, x in W.PENETRATION[n].items())
    assert 5 < worst < 13                                                 # the size of disagreement printed in the text


def test_small_formulas():
    assert near(W.minutes_at(70), 100) and near(W.minutes_at(90), 1)      # HTM 01-01 part D
    x = W.blend(28.014, 1.5213, 13.87)
    assert near(28.014 * x + 1.5213 * (1 - x), 13.87)
    assert near(W.zero_limit(100), 2.996, 1e-3)
    rng = random.Random(5)
    trials = 20000
    assert abs(sum(all(rng.random() > .1 for _ in range(12)) for _ in range(trials)) / trials - W.missed(.1, 12)) < .01
