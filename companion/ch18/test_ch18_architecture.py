"""Hand calculations and a second route (random histories of failures) for chapter 18."""
import math
import random

import pytest

import ch18_architecture as a
import ch18_studio as st
from bookdata import read


def d(k):
    return read("design", k)


def test_one_unit_by_hand():
    assert a.off(6000, 8) * 8760 == pytest.approx(11.664, abs=1e-3)


@pytest.mark.parametrize("name,need,n", [("sterilizer", 4, 5), ("generator", 2, 3), ("first_pass", 1, 2),
                                         ("second_pass", 1, 2), ("pretreatment", 1, 1)])
def test_groups_reproduce_the_design(name, need, n):
    u = a.off(d(name + "_mtbf"), d(name + "_mttr"))
    g = a.group_off(need, n, u, d("common_cause_fraction"), d(name + "_mttr"))
    assert 1 - g == pytest.approx(d(name + "_group_availability"), rel=1e-4)


def test_two_units_by_hand():
    u = 24 / 2524
    own, com = .95 * u, .05 * u
    assert a.group_off(1, 2, u, .05, 24) == pytest.approx(com + (1 - com) * own ** 2, rel=1e-12)


def test_buffer_against_random_histories():
    """Two independent units, one needed, tank of 4 h. Exaggerated failure rate so that the sample is large."""
    rng = random.Random(18)
    up, rep, tb = 60.0, 24.0, 4.0
    t, end = 0.0, 4e6
    state = [True, True]
    nxt = [rng.expovariate(1 / up) for _ in state]
    down_since, lost, total = None, 0.0, 0.0
    while t < end:
        i = 0 if nxt[0] < nxt[1] else 1
        t = nxt[i]
        state[i] = not state[i]
        nxt[i] = t + rng.expovariate(1 / (up if state[i] else rep))
        if not any(state) and down_since is None:
            down_since = t
        elif any(state) and down_since is not None:
            total += t - down_since
            lost += max(0.0, t - down_since - tb)
            down_since = None
    u = a.off(up, rep)
    assert total / t == pytest.approx(a.group_off(1, 2, u, 0.0, rep), rel=0.03)
    assert lost / t == pytest.approx(a.group_off(1, 2, u, 0.0, rep, tb), rel=0.04)


def test_break_even_length_makes_costs_equal():
    x = a.break_even_length()
    assert a.steam_cost(x) == pytest.approx(a.steam_cost(), rel=1e-12)
    assert a.steam_cost(x - 20) < a.steam_cost() < a.steam_cost(x + 20)


def test_tank_volume_reproduces_the_design():
    v, reserve = a.tank_volume(4)
    assert v == d("permeate_tank_volume") and reserve == pytest.approx(d("tank_reserve_volume"), rel=1e-3)
    assert a.water_age(v) == pytest.approx(d("tank_turnover_time"), rel=1e-3)


def test_mixing_tank_against_small_steps():
    tau, c, t, dt = 9.89, 28.0, 0.0, 1e-4
    while c < 50:
        c += (200 - c) / tau * dt
        t += dt
    assert a.time_to_limit(28, 200, 50, tau) == pytest.approx(t, abs=1e-3)


def test_pressure_by_hand():
    p = a.steam_pressure(d("steam_main_flow"), d("steam_branch_flow"))
    assert p == pytest.approx(math.sqrt(800 ** 2 - 1600 * (56.417 + 10.561)), abs=1e-3)
    assert a.steam_pressure(1e-6, 1e-6) == pytest.approx(800, abs=1e-6)


def test_pressure_against_small_steps_with_density_from_the_pressure():
    """March along main and branch: dP = -(friction at 800 kPa per step) * 800 / P."""
    p, n = 708.0, 20000
    for drop in (d("steam_main_pressure_drop"), d("steam_branch_pressure_drop")):
        for _ in range(n):
            p -= drop / n * 800 / p
    assert a.steam_pressure(d("steam_main_flow"), d("steam_branch_flow"), 708.0) == pytest.approx(p, abs=0.05)


def test_heat_of_steam_and_pipe_loss_reproduce_the_design():
    e = a.heat_per_kg()
    assert e["generator"] + e["feed_tank"] == pytest.approx(a.steam_heat_day() / d("steam_design_day"), rel=1e-3)
    assert a.pipe_loss(26.7) == pytest.approx(d("steam_main_heat_loss_per_metre"), rel=2e-3)


def test_cover_by_hour_is_never_shorter_than_the_chosen_reserve():
    c = a.cover_by_hour(d("permeate_tank_volume"))
    assert min(c) == pytest.approx(5.62, abs=0.01) and min(c) > d("tank_reserve_hours")
    h, f = a.options(hourly=True), a.options()
    assert h["none"]["off"] < f["none"]["off"]
    assert h["line"]["saved"] > h["tank"]["saved"] > h["train"]["saved"] > 0


def test_two_units_both_needed_common_cause_shortens_the_time():
    u = 24 / 2524
    assert a.group_off(2, 2, u, .05, 24) * 8760 == pytest.approx(161.6, abs=0.05)
    assert a.group_off(2, 2, u, 0.0, 24) * 8760 == pytest.approx(165.8, abs=0.05)


def test_dominated_option_moves_the_scale():
    """Crossing of 'none' and 'line' by hand: 0.8 (1 - w) = w without the train."""
    s = a.scores(a.with_cost_weight(0.8 / 1.8))[1]
    assert s["line"] == pytest.approx(s["none"], abs=1e-9)


def test_water_balance_closes():
    loss = d("permeate_design_day") * .03 / 1.03
    s = (d("softened_water_process_design_day") + d("dialysis_water_design_day") + d("first_pass_concentrate_design_day")
         + d("rinse_water_design_day") + d("filter_backwash_design_day") + d("softener_waste_design_day")
         + d("makeup_water_design_day") / 1000 + loss)
    assert s == pytest.approx(d("raw_water_design_day"), rel=1e-3)


def test_order_of_the_options():
    o = a.options()
    assert o["line"]["saved"] > o["tank"]["saved"] > o["train"]["saved"] > 0
    assert a.hour_price("tank") < a.hour_price("line") < a.hour_price("line", "tank")
    for hourly in (False, True):                      # with soft water counted the tank is never the best purchase
        assert a.hour_price("line", "tank", soft=.5, hourly=hourly) < a.hour_price("tank", soft=.5, hourly=hourly)


def test_studio_by_hand():
    assert st.reserve() == pytest.approx(5.1)
    assert st.break_even() == pytest.approx(0.44361 * 84 / 0.48, rel=1e-3)
    assert st.hours(1, 1)[0] == pytest.approx(8760 * 36 / 2036 * math.exp(-5.1 / 36), rel=1e-12)
    assert st.hours(2, 1)[2] < st.hours(1, 2)[2]        # there the second train wins, not the second line
