"""Second routes for the relations of chapter 29."""
import math
import random

import ch29_logic as L
import ch29_parts as P
from ch29_skid import D, G, density, design_point, head, shaft_kw, skid, speed_for, table, train, valve_flow, wall_silica, winter_setting


def test_project_values_are_reproduced():
    q = D("first_pass_permeate_flow") / D("first_pass_recovery") + D("first_pass_recycle_flow")
    assert math.isclose(q, D("first_pass_pump_flow"), rel_tol=1e-3)
    w = q / 3.6 * (D("first_pass_feed_pressure_winter") - .2) / D("high_pressure_pump_efficiency")
    assert math.isclose(w, D("first_pass_pump_power"), rel_tol=1e-3)
    assert math.isclose(w / 1.2, D("first_pass_specific_energy"), rel_tol=1e-3)
    qk = 1.2 / D("first_pass_recovery_kabul")
    wk = qk / 3.6 * (D("first_pass_feed_pressure_winter_kabul") - .2) / .5
    assert math.isclose(wk, D("first_pass_pump_power_kabul"), rel_tol=1e-3)


def test_own_march_gives_the_pressure_of_chapter_28():
    for t, key, tds in ((10., "winter", "first_pass_permeate_tds_winter"), (26., "summer", "first_pass_permeate_tds")):
        m = design_point(t)
        assert math.isclose(m["pf"], D("first_pass_feed_pressure_" + key), rel_tol=1e-3)
        assert math.isclose(m["tds"], D(tds), rel_tol=1e-3)


def test_water_and_salt_leave_as_much_as_enters():
    m = train(1.9, 875., 1.18, 10.)
    assert math.isclose(m["permeate"] + m["concentrate"], 1.9, rel_tol=1e-9)
    assert math.isclose(1.9 * 875, m["permeate"] * m["tds"] + m["concentrate"] * m["conc_tds"], rel_tol=1e-9)


def test_skid_solution_obeys_every_equation_and_returns_the_design():
    w, m = winter_setting()
    r = skid(10., 1., **w)
    assert math.isclose(r["permeate"], 1.2, rel_tol=2e-3) and math.isclose(r["recovery"], .7, rel_tol=2e-3)
    s = skid(26., 1., **w)
    pf = .2 + density(26.) * G * head(s["pump"]) / 1e6 - (s["pump"] / w["kv_out"]) ** 2 * .1
    assert math.isclose(pf, s["pf"], rel_tol=1e-3)
    assert math.isclose(s["pump"], s["permeate"] + s["drain"] + s["recycle"], rel_tol=1e-3)
    # hand check with ends' mean pressure and the area mean of the march; it does not close by construction
    hand = 2.066 * ((s["pf"] + s["pc"]) / 2 - .05 - s["dpi"])
    assert .001 < abs(hand / s["permeate"] - 1) < .006


def test_silica_at_the_wall_uses_the_recovery_of_its_element():
    w, m = winter_setting()
    s = skid(26., 1., **w)
    y = 1 - s["rows"][-1]["flow"] / s["rows"][-2]["flow"]                     # from flows, not from the solver's y
    assert math.isclose(wall_silica(s, s["recovery"]), math.exp(.7 * y) * 22 / (1 - s["recovery"]), rel_tol=1e-3)
    assert abs(wall_silica(m, .7) / (1.1 * 22 / .3) - 1) < .015               # at the design point the factor is 1.10


def test_read_pump_curve_agrees_with_its_own_efficiency():
    """The booklet gives power per stage and mean efficiency; the head of 19 stages must join them (6 %)."""
    for v in (1.2, 1.9, 2.6, 3.4):
        eta = density(20.) * G * table("head_19_m", v) / 19 * v / 3600 / 1000 / table("shaft_kw_per_stage", v)
        assert abs(eta / (table("efficiency_pct", v) / 100) - 1) < .08
    for v in (1.0, 2.0, 3.0):
        assert abs(table("head_19_m", v) / 19 / (table("head_17_m", v) / 17) - 1) < .01


def test_speed_found_gives_the_wanted_rise():
    s = speed_for(1.9, .5406, 26.)
    assert math.isclose(density(26.) * G * head(1.9, s) / 1e6, .5406, rel_tol=1e-6)
    assert shaft_kw(1.9, s, 26.) < .5 * shaft_kw(1.9, 1., 26.)


def test_recovery_errors_by_random_draws():
    rng, y, r = random.Random(2), .7, .02
    pd, df, pf = [], [], []
    for _ in range(60000):
        p, d, f = y * rng.gauss(1, r), (1 - y) * rng.gauss(1, r), rng.gauss(1, r)
        pd.append(p / (p + d)), df.append(1 - d / f), pf.append(p / f)
    sd = lambda x: math.sqrt(sum((a - sum(x) / len(x)) ** 2 for a in x) / len(x))      # noqa: E731
    e = P.recovery_errors(y, r)

    def close(a, b):
        return abs(a / b - 1) < .03
    n = 4000
    assert close(sd(pd[:n]), e["permeate and drain"]) and close(sd(df[:n]), e["drain and feed"])
    assert close(sd(pf[:n]), e["permeate and feed"])


def test_flush_volume_by_small_steps():
    v, vh, c, dv = P.flush_volume(2349, 16, 100), P.hold_up()[1], 2349., 1e-6
    n = 0
    while c > 100:
        c += (16 - c) * dv / vh
        n += 1
    assert math.isclose(n * dv, v, rel_tol=1e-3)


def test_leak_and_mixing_by_hand():
    q = .6 * .5e-6 * math.sqrt(2 * 1.082e6 / 999.8) * 3600
    assert math.isclose(P.leak_flow(.5, 1.082, 10), q, rel_tol=1e-3)
    assert math.isclose(P.mix(1.2, 16., q, 2349.), (19.2 + q * 2349) / (1.2 + q), rel_tol=1e-9)
    assert P.mix(1, 5, 0, 1e6) == 5


def test_middle_pressure_puts_the_second_valve_at_its_limit():
    m = P.highest_middle_pressure(90.75, 10.)
    assert math.isclose(P.valve_limit(m, 10.), m - 90.75, rel_tol=1e-9)
    assert valve_flow(1., .1) == 1.


def test_fibre_angle_from_two_force_balances():
    a = math.atan(math.sqrt(2))
    assert math.isclose(math.sin(a) ** 2 / math.cos(a) ** 2, 2)          # hoop : axial = 2 : 1
    assert math.isclose(P.end_force(1.0), 8107., rel_tol=1e-3)


def test_sequence_breaks_no_rule_and_the_faulty_one_does():
    n, bad = L.examine(L.next_state)
    assert n == 8 * 2 * 2 ** 12 and not bad
    assert not L.normal_day(L.forgetful)[1]
    for number, program in L.SEEDED.items():                                  # every rule can fail
        assert any(rule.startswith(str(number)) for _, rule in L.examine(program)[1]), number
    assert L.normal_day()[0] == ["stop", "fill", "ramp", "rinse", "produce", "flush", "stop"]


def test_trip_needs_a_person_and_cleaning_needs_a_release():
    back = [*L.START, dict(run=True, suction_ok=False), {}, L.RUN, L.DONE]
    assert L.follow(back)[0][-4:] == ["fault"] * 4
    assert L.follow([*back, dict(L.RUN, reset=True)])[0][-1] == "flush"
    assert L.follow([*back, dict(reset=True, suction_ok=False)])[0][-1] == "fault"
    clean = [dict(clean_key=True, spool_in=True), {}, dict(time_done=True), *L.START, L.DONE, L.DONE]
    assert L.follow(clean)[0][-3:] == ["rinse"] * 3
    assert L.follow([*clean, dict(L.DONE, released=True)])[0][-1] == "produce"
    # the memory survives a stop in the middle
    assert L.follow([*clean, {}, dict(time_done=True), *L.START, L.DONE])[0][-1] == "rinse"


def test_warming_in_the_pump_is_less_than_all_shaft_power():
    lost = 992 - 519
    assert math.isclose(P.pump_warming(1.9, .9468, 10.), lost / (1.9 / 3.6 * 4190), rel_tol=.02)


def test_stored_energy_by_adding_small_expansions():
    """Work of the gas on the way down minus the work on the outside air."""
    p1, v, work = 90.75e3 + 1.0e6, .0267, 0.0
    vol, dv, pv = v, 1e-6, p1 * v
    while pv / vol > 90.75e3:
        work += (pv / (vol + dv / 2) - 90.75e3) * dv
        vol += dv
    e = P.stored_energy(v, 1.0)
    assert math.isclose(work, e[1], rel_tol=1e-3) and 2.0e9 < e[2] < 2.2e9 and e[1] > 5000 * e[0]


def test_drain_line_drops_add_up_and_nothing_boils():
    for p1 in (1223.0, 781.0):
        kv, steps = P.drain_line(.5143, p1, 90.75, .22, .55)
        assert math.isclose(sum(d for _, d, _ in steps), p1 - 90.75, rel_tol=1e-12)
        assert all(d < limit for _, d, limit in steps)
        series = (1 / .22 ** 2 + 1 / kv ** 2 + 1 / .55 ** 2) ** -.5
        assert math.isclose(series * math.sqrt((p1 - 90.75) / 100), .5143, rel_tol=1e-9)


def test_revised_array_agrees_with_the_revised_design_file():
    """Own march of chapter 29 in 1:1:1 against companion/revised_water, which uses the march of chapter 28."""
    from ch29_skid import design_point
    from bookdata import read
    m = design_point(10.0, array=(1, 1, 1))
    assert abs(m["pf"] - read("revised_water", "first_pass_feed_pressure_winter")) < 1e-3
    assert abs(m["drop"] * 1000 - read("revised_water", "membrane_pressure_drop")) < .5
    assert 1.50 < read("revised_water", "high_pressure_stop") < read("revised_water", "highest_skid_pressure")
