import math
import random

from ch22 import ch22_door as D
from ch22 import ch22_exposure as E
from ch22 import ch22_logic as G
from ch22 import ch22_points as P
from ch22 import ch22_records as R
from bookdata import read
from steam import p_sat, saturated, t_sat


def test_slope_against_finite_difference():
    assert math.isclose(P.slope(134), (t_sat(305) - t_sat(303)) / 2, rel_tol=3e-3)
    assert math.isclose(P.slope(121), (t_sat(206) - t_sat(204)) / 2, rel_tol=3e-3)


def test_air_gap_goes_both_ways():
    for y in (.01, .03, .08):
        assert math.isclose(P.air_from_gap(304.2, P.temperature_gap(304.2, y)), y, abs_tol=1e-6)


def test_dip_by_hand():
    """First seconds after the valve closes: rate = -(bleed + q/h) / (V drho/dT)."""
    rows = E.simulate(170)
    v = read("design", "chamber_volume")
    heat = read("design", "load_heat_capacity") + read("design", "door_heat_capacity")
    load = E.SET - (E.SET - E.T_LOAD0) * math.exp(-E.UA * 150 / heat)       # nearly constant steam temperature
    lost = 6 / 3600 + E.UA * (E.SET - load) / saturated(t=135.5).hfg
    rate = -lost / (v * E.density_slope(135.5))
    found = (rows[1510][1] - rows[1500][1])
    assert math.isclose(found, rate, rel_tol=.05)


def test_mass_balance_of_the_dip():
    """Second route: steam in minus steam out equals the change of the stored mass."""
    v, dt = read("design", "chamber_volume"), .05
    rows, heat = E.simulate(300, dt), read("design", "load_heat_capacity") + read("design", "door_heat_capacity")
    load, net = E.T_LOAD0, 0.0
    for _, t, _, supply in rows[:-1]:
        q = max(0.0, E.UA * (t - load))
        net += (supply / 3600 - E.BLEED / 3600 - q / saturated(t=t).hfg) * dt
        load += q / heat * dt
    stored = v * (1 / saturated(t=rows[-1][1]).vg - 1 / saturated(t=rows[0][1]).vg)
    assert abs(net - stored) < .002
    coarse = E.simulate(300, .1)
    assert abs(coarse[2100][1] - rows[4200][1]) < .02


def test_timers():
    x = [135] * 5 + [133] * 3 + [135] * 4
    assert E.timers(x, 1.0) == (7.0, 4.0)


def test_door_force_and_design():
    assert math.isclose(D.force(read("design", "exposure_pressure_gauge")), read("design", "door_load_operating"), rel_tol=1e-3)


def test_crack_time_in_small_steps():
    p0, tk, v = read("design", "atmospheric_pressure") * 1000, 373.15, read("design", "chamber_volume")
    rho = p0 / (D.R_AIR * tk)
    area, dp, t, dt = math.pi * .008, 1e4, 0.0, 1e-6
    while dp > 0:
        dp -= D.R_AIR * tk / v * .6 * area * math.sqrt(2 * rho * dp) * dt
        t += dt
    assert abs(t - D.crack_time(10)) < 1e-4


def test_dead_time_by_random_failures():
    """Second route: failure times are drawn; no average of a formula is used."""
    assert math.isclose(D.dead_two_random(.5, 1, .1, 200_000), D.dead_two(.5, 1, .1), rel_tol=.03)
    x = .01
    assert math.isclose(D.dead_one(x, 1), x / 2, rel_tol=.01)
    assert math.isclose(D.dead_two(x, 1), x * x / 3, rel_tol=.02)


def test_sequence():
    assert G.normal_cycle() == ["ready", "lock", "evacuate", "pulse", "evacuate", "pulse", "evacuate", "pulse",
                                "heat", "hold", "exhaust", "down", "dry", "air", "passed", "ready"]
    assert G.every_case(G.next_state) == (13 * 2 ** 17, {})
    assert not G.every_case(G.supplier_next)[1]             # the state test does not find the fault
    assert set(G.every_case(G.first_next, G.first_outputs)[1]) == {G.DOOR_RULE}


def test_loading_door_waits_for_the_sterile_door():
    i = dict.fromkeys(G.INPUTS, False) | G.WELL | {"key": True, "no_pressure": True}
    assert G.next_state("passed", i) == "ready"
    assert G.next_state("passed", i | {"sterile_locked": False}) == "passed"
    assert not G.outputs("ready", i | {"sterile_locked": False})["door_load"]
    assert G.first_next("passed", i | {"sterile_locked": False}) == "ready"


def test_no_start_and_no_steam_without_jacket_pressure():
    go = dict.fromkeys(G.INPUTS, False) | G.WELL | {"start": True, "no_pressure": True}
    assert G.next_state("ready", go) == "lock"
    assert G.next_state("ready", go | {"jacket_low": True}) == "ready"
    for s in G.STATES:                                       # whatever the state: no chamber steam in the next one
        after = G.next_state(s, G.WELL | dict.fromkeys(G.INPUTS[4:], False) | {"jacket_low": True})
        assert not G.outputs(after, go)["steam"]


def test_door_release_setting():
    area = math.pi / 4 * (read("revised_vessel", "door_pressure_diameter_revised") / 1000) ** 2
    assert (read("revised_vessel", "door_release_setting") + .05) * 1000 * area < read("revised_vessel", "door_release_force")


def test_every_stop_input_stops_the_exposure():
    i = dict.fromkeys(G.INPUTS, False) | G.WELL | {"in_band": True}
    assert G.next_state("hold", i) == "hold"
    for k in ("stop", "air_detected", "jacket_low", "pressure_high", "timeout"):
        assert G.next_state("hold", i | {k: True}) == "abort"
    for k in G.WELL:
        assert G.next_state("hold", i | {k: False}) == "abort"


def test_longest_cut():
    assert E.longest_cut(134.5, 2) == 22 and E.longest_cut(134.0, 1) == 26


def test_every_active_state_stops_without_services():
    base = dict.fromkeys(G.INPUTS, True) | {"services": False, "pressure_high": False, "timeout": False}
    assert all(G.next_state(s, base) == "abort" for s in G.ACTIVE)


def test_histories_find_the_fault():
    assert G.examine_histories(G.next_state, 500)[1] == 0
    assert G.examine_histories(G.supplier_next, 500)[1] > 100


def test_chain_finds_every_single_change():
    rng = random.Random(3)
    rows = [f"{k} {rng.uniform(134, 136):.2f}" for k in range(200)]
    good = R.chain(rows)
    assert R.first_broken(rows, good) is None
    for k in (0, 57, 199):
        assert R.first_broken(rows[:k] + ["x"] + rows[k + 1:], good) == k


def test_evacuation_by_steps():
    v, p, t, dt = read("design", "chamber_volume"), 150.0, 0.0, 1e-4
    while p > 10:
        p -= p * 60 / 60 / v * dt
        t += dt
    assert abs(t - G.evacuation_time(150, 10, 60)) < 1e-3


def test_scene():
    rec = [r[2] for i, r in enumerate(E.simulate(400)) if i % 10 == 0]
    end = next(n for n in range(2, 400) if E.timers(rec[:n], 1.0)[0] >= 240)
    assert E.timers(rec[:end], 1.0)[1] == 181
    assert min(rec[60 * i] for i in range(5)) >= 134.0      # the one-minute print shows no dip
    assert min(rec[:end]) < 133
    assert math.isclose(p_sat(135.5), 317.8, abs_tol=.1)
