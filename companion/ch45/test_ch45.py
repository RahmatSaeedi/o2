"""Hand calculations and second routes. None of them calls the function that it tests to get the expected value."""
import math

import pytest

import ch45_model as M
import steam
from bookdata import read
from ch45_kabul import causes, coldest, motor_factor, pump_down, pump_needed, pump_size, recovery, revised, ring_pressure, set_points, studio, suction
from ch45_sensitivity import (BANDS, FIVE, arrivals, day, first_order, instant_peak, sample, triangle_sd, units, worst_minute)
from ch45_verify import by_hand, chain, cycle_steam, d, energy_day, hand_gap, morning, salt, steam_day, water_leaves
from design_cycle import cycle_minutes


@pytest.fixture(scope="module")
def base():
    return M.run()


def test_harness_changes_nothing(base):
    for key in ("units_design_day", "raw_water_design_day", "steam_design_day", "electric_energy_design_day"):
        assert base[key] == pytest.approx(d(key), rel=1e-4)
    with pytest.raises(KeyError):
        M.run(change={"no_such_input": 1})


def test_water_two_routes():
    v = chain()
    assert v["raw"] == pytest.approx(sum(water_leaves().values()), rel=2e-4)
    assert v["permeate"] == pytest.approx(1.03 * (0.6456 + 4.1707 + 10.08 + 5.1287), rel=1e-4)
    assert v["raw"] == pytest.approx(47.157 * (1 + 7 * 268.38 / 50 / 1000) + 3.310, rel=1e-4)


def test_salt_closes():
    s = salt()
    assert s["into"] == pytest.approx(s["out"], rel=2e-3)


def test_steam_of_a_cycle():
    m, q = cycle_steam(50.2, 207.3, 90.0)
    assert m == pytest.approx(d("steam_per_cycle_chamber"), rel=1e-3)
    cond, fill = by_hand()
    assert cond == pytest.approx(16726 / (2674.1 - 563.5), rel=1e-3)
    assert 1.03 < (cond + fill) / m < 1.05
    a, b = hand_gap()                                      # the two causes, each with its number, close the gap
    assert a + b == pytest.approx(cond + fill - m, abs=0.005)
    assert a == pytest.approx(3.82 * 135 / 2110.6, rel=0.05)


def test_steam_and_energy_of_the_day():
    assert sum(steam_day().values()) == pytest.approx(d("steam_design_day"), rel=1e-4)
    e, parts, drop, _ = energy_day()
    assert sum(parts.values()) == pytest.approx(e)
    assert parts["not explained"] == pytest.approx(drop, abs=0.3)
    assert drop / e < 0.03


def test_morning():
    g = morning()
    assert g["tau"] == pytest.approx(816.1 * 500 / (962.07 / 112) / 3600, rel=1e-3)
    assert g["rows"]["cold"]["warm"] == pytest.approx((200.8 * 112 + 207.3 * 68) / 2110.6, rel=1e-3)
    assert g["rows"]["ordinary"]["warm"] == pytest.approx((200.8 * 46.1 + 207.3 * 2.1) / 2110.6, rel=5e-3)
    assert g["rows"]["ordinary"]["hours"] == pytest.approx(4 * (4.59 + 8.24) / 69.4, rel=5e-3)
    assert g["rows"]["ordinary"]["hours"] < d("daily_test_time") < g["rows"]["cold"]["hours"]
    # night cooling step by step instead of the exponential
    t = 134.0
    for _ in range(7 * 3600):
        t -= g["ua"] * (t - 22) / (g["mass"] * 500)
    assert t == pytest.approx(g["rows"]["ordinary"]["start"], abs=0.05)


def test_units_low_expected_high():
    for i, key in ((0, "units_design_day_low"), (1, "units_design_day"), (2, "units_design_day_high")):
        assert units(*(BANDS[k][i] for k in FIVE)) == pytest.approx(d(key), rel=1e-4)


def test_spread_two_routes():
    _, _, parts, u = first_order()
    v = sample(20000)
    mean = sum(v) / len(v)
    sd = math.sqrt(sum((x - mean) ** 2 for x in v) / len(v))
    assert sd / mean == pytest.approx(u, rel=0.03)
    assert triangle_sd(2, 2.5, 3) == pytest.approx(0.5 / math.sqrt(6))
    assert sum(sample(20000, together=True)[i] for i in (19000,)) > v[19000] * 1.15


def test_worst_minute_is_a_bound(base):
    import random
    one, rng, seen10, seen14 = cycle_minutes(base), random.Random(1), [], []
    for _ in range(25):
        a = arrivals(rng)
        seen10.append(day(367.07, a, 10, one)["minute"])
        seen14.append(day(367.07, a, 14, one)["minute"])
    assert max(seen10) == pytest.approx(worst_minute()[3], rel=1e-3)
    assert max(seen14) == pytest.approx(worst_minute()[0] + worst_minute()[2], rel=1e-3)
    # half minutes: at 14 min the pulse still meets the last half minute of heating, at 14.5 min no longer
    assert instant_peak(10) == instant_peak(14) == pytest.approx(141.43 + 54.62 + 6.56, abs=0.05)
    assert instant_peak(14.5) == pytest.approx(148.0, abs=0.05)
    # by brute force: every offset of two machines, in whole minutes
    top = lambda t: max(one[i] + (one[i - t] if i >= t else 0) for i in range(56))      # noqa: E731
    assert max(top(t) for t in range(10, 56)) == pytest.approx(141.43 + 54.62, rel=1e-3)
    assert max(top(t) for t in range(14, 56)) == pytest.approx(141.43, rel=1e-3)


def test_altitude():
    rows = {r[0]: r for r in set_points()}
    assert rows["exposure_pressure"][3] == pytest.approx(304.2 - 90.75 + 81.58, abs=0.02)
    assert steam.p_sat(rows["exposure_pressure"][5]) == pytest.approx(295.03, abs=0.05)
    assert rows["pulse_low_pressure"][3] < steam.p_sat(22)
    assert suction(90, 90.75) - suction(90, 81.58) == pytest.approx(9.17e3 / 965.3 / 9.80665, rel=1e-2)
    # pump-down in small steps
    p, t, dt = 90.75, 0.0, 1e-3
    while p > 10:
        p -= p * 60 / 60 / 0.95691 * dt
        t += dt
    assert t == pytest.approx(pump_down(90.75), abs=0.005)
    assert motor_factor(1791) == pytest.approx(0.9525, abs=1e-3)


def test_ring_pump_and_cold_water():
    # by hand: 3 kW into 5 L/min, 5 of 8 L/min fresh
    warm = 26 + 3 / 8 * 3 * 60 / (5 * 4.186)
    low = steam.p_sat(warm) + 1.12
    assert ring_pressure(26) == pytest.approx(low)
    assert pump_needed(26, 90.75) == pytest.approx(0.9569 * 24 * math.log((90.75 - low) / (10 - low)), rel=1e-3)
    assert pump_size(26, 90.75) == pytest.approx(read("ch21", "vacuum_pump_nominal_flow_summer"), rel=0.01)
    assert 60 < pump_size(22, 81.58) < 62
    assert coldest() == pytest.approx(7.2, abs=0.06)
    assert coldest(False) == pytest.approx(7.0, abs=0.06)


def test_one_cause_at_a_time():
    c = causes()
    assert c["elevation"]["raw_water_design_day"] == pytest.approx(c["Herat"]["raw_water_design_day"], rel=1e-3)
    assert c["silica"]["carbon_contact_time_real"] == pytest.approx(290 / 2000 * 60)
    assert c["ions"]["carbon_contact_time_real"] == pytest.approx(c["Herat"]["carbon_contact_time_real"])
    assert c["ions"]["softener_regenerations_design_day"] > 1.4
    for key in ("raw_water_design_day", "carbon_contact_time_real", "first_pass_feed_pressure_winter"):
        assert c["Kabul"][key] == pytest.approx(read("design", key + "_kabul"), rel=1e-3)


def test_silica_and_studio():
    assert recovery(28, 8)[0] == pytest.approx(1 - 1.1 * 28 / 83.17, abs=1e-4)
    s = studio()
    assert s["recovery"] == 0.75
    assert s["contact"] == pytest.approx(290 / 1600 * 60, rel=1e-3)
    assert s["raw_program"] == pytest.approx(s["raw"], rel=1e-3)
    assert s["motor"] == pytest.approx(0.896)
    assert 1.02 < s["head"] / 113.1 < 1.04
    assert s["p"] == pytest.approx(74.21, abs=0.05)


def test_answers():
    from ch45_answers import clapeyron, cold_threshold, recovery_elasticity
    slope, dv, product, table = clapeyron()
    assert product == pytest.approx(table, rel=1e-3)
    assert cold_threshold() == pytest.approx(4.4, abs=0.05)
    from design_site import silica_solubility
    assert 1 - 1.1 * 28 / silica_solubility(cold_threshold()) == pytest.approx(0.60, abs=2e-3)
    # recovery, by changing it 0.1 percent in the chain
    a, b = chain(Y=0.7007)["raw"], chain(Y=0.6993)["raw"]
    assert (a - b) / 0.002 / chain()["raw"] == pytest.approx(recovery_elasticity(20.626, 0.70, 52.24, 268.38), rel=2e-3)


def test_first_list_against_revised_design():
    r = revised()
    assert r["need"] == pytest.approx((108.8, 118.2), abs=0.1)              # chapter 29, by its own route
    assert r["first_pump"] == pytest.approx([113.1 / 108.8, 112.0 / 118.2], abs=2e-3)
    assert r["contact"] == pytest.approx(read("revised_water", "carbon_contact_time_first_winter_kabul"), abs=0.02)
    assert r["wall"] == pytest.approx(0.4768 / 0.4013, abs=2e-3)
    assert r["door"] == pytest.approx(read("design", "door_load_design") / (read("design", "door_load_operating") * 227.0 / 213.45), abs=5e-3)
    assert r["contact_off"] == pytest.approx(0.340 / 2.0 * 60)
    assert r["ring_steam"] == pytest.approx(read("revised_vessel", "sterilizer_cold_start_steam_bound") - 21.7, abs=0.1)
