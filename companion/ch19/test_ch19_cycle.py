"""Chapter 19: the project numbers are reproduced, and each formula is tested on another road."""
import math

import pytest

from ch19_checks import critical_flow, door_series, door_share, door_share_pulse, dried, dryable, ratio, ratio_formula
from bookdata import read
from ch19_cycle import D, admission, admission_small_steps, cycle, jacket, night, saturated, wet
from ch19_profile import STEP, by_phase, moving_mean, series, steady, together, utilities


def near(a, b, rel=1e-3):
    assert a == pytest.approx(b, rel=rel)


def test_project_numbers_are_reproduced():
    c, j, u, occ = cycle(), jacket(), utilities(), D("sterilizer_occupied_time")
    for a, b in zip(c["rows"], D("steam_pulse_masses")):
        near(a["steam"], b)
    near(c["rows"][-1]["steam"], D("steam_heating_mass"))
    for a, b in zip(c["rows"], D("load_temperature_after_admissions")):
        near(a["t_load"], b)
    near(c["q_load"] + c["q_door"], D("heat_to_load_and_doors"))
    near(c["fill"], D("steam_fill_mass"))
    near(c["cond"], D("chamber_condensate_per_cycle"))
    near(c["steam"], D("steam_per_cycle_chamber"))
    near(c["steam"] + j["flow"] * occ / 60, D("steam_per_cycle"))
    near(j["loss"], D("sterilizer_heat_loss"))
    near(j["flow"], D("jacket_steam_flow"))
    near(max(series()), D("steam_peak_flow_sterilizer"))
    near(u["cool"], D("exhaust_cooling_water_per_cycle"))
    near(u["water"], D("soft_water_per_cycle"))
    near(u["energy"], D("electric_energy_per_cycle"))
    near(cycle(steel=4)["steam"] + j["flow"] * occ / 60, D("steam_per_cycle_low"))
    near(cycle(steel=12)["steam"] + j["flow"] * occ / 60, D("steam_per_cycle_high"))


def test_balance_closes_by_hand():
    """Energy in the chamber before + in - out = after, written from the results, not from the solved formula."""
    p1, p2, v, q = 10, 150, D("chamber_volume"), 6238.0
    h = D("supply_enthalpy")
    fill, cond = admission(v, p1, p2, h, q)
    s1, s2 = saturated(p=p1), saturated(p=p2)
    before, after = v / s1.vg * (s1.hg - p1 * s1.vg), v / s2.vg * (s2.hg - p2 * s2.vg)
    near(before + (fill + cond) * h - cond * s2.hf - q, after, 1e-9)


def test_condensate_temperature_changes_little():
    c = cycle()
    for r in c["rows"]:
        two = admission_small_steps(D("chamber_volume"), r["p1"], r["p2"], c["h_in"], r["q_load"] + r["q_door"])
        assert 0 < 1 - two / r["steam"] < 0.04


def test_no_heat_no_wall():
    """Without a load the steam only fills the space; a little of it even has energy to spare (superheat)."""
    fill, cond = admission(1.0, 10, 150, wet(400, 1.0).h, 0.0)
    assert cond < 0 < fill


def test_profile_adds_up():
    near(sum(series()) * STEP / 60, D("steam_per_cycle"))
    u = utilities()
    near(sum(r[1] * r[2] for r in by_phase()), u["water"])
    near(sum(r[1] * r[3] for r in by_phase()), u["drain"])
    near(sum(r[1] * r[4] for r in by_phase()) / 60, u["energy"])


def test_interval_without_overlap():
    one = max(together([0])) + jacket()["flow"]
    assert max(together([0, 14.4])) > one + 1
    near(max(together([0, 14.5])), one, 1e-9)
    assert D("pulse_time") * 3 + D("evacuation_time") * 2 + D("heating_time") == 14.5


def test_revised_cycle():
    """The revised numbers printed in the chapter, calculated again with this chapter's own program."""
    def rev(key):
        return read("revised_steam", key)
    t, p = rev("operating_set_point"), rev("sterilizer_supply_pressure")
    c, hot = cycle(t_exp=t, p_supply=p), cycle(t_exp=t, p_supply=p, td0=118)
    for r, m in zip(c["rows"], rev("steam_admission_masses")):
        near(r["steam"], m)
    # doors at 118 C are hotter than the steam of a pulse (111 C): they take no steam and give no heat back
    for x, peak in ((c, rev("steam_peak_instant_machines")), (hot, 144.2)):
        first, heating = x["rows"][0]["steam"], x["rows"][3]["steam"]
        near(first / 1.5 * 60 + heating / 5 * 60 + 5 * jacket()["flow"], peak)
    evac, pulse, heat = D("evacuation_time"), D("pulse_time"), D("heating_time")
    near(4 * evac + 3 * pulse + heat + rev("exposure_phase_time") + 3 + 20 + 2, rev("cycle_time"))
    near(3 * pulse + 3 * evac + heat, rev("start_interval_without_overlap"))
    u = utilities()
    near(u["water"] + D("vacuum_pump_fresh_water") * evac, rev("soft_water_per_cycle"))


def test_door_two_routes():
    for t in (30, 90, 300):
        near(door_share(t), door_series(t), 0.01)


def test_drying_ratio_does_not_depend_on_mass():
    f, e, c, _ = dryable(10)
    s = saturated(t=134)
    near(e, (134 - saturated(p=10).t) / 2279, 0.002)
    near(c, 112 / (D("supply_enthalpy") - s.hf), 1e-4)
    assert 0.7 < f < 0.76
    for water in (c, 5 * c):
        near(dried(water / c, water, 10) / water, ratio(10))          # five times the mass, the same ratio
    for p in (3, 5, 10, 20):
        near(ratio(p), ratio_formula(p), 0.005)
        assert ratio(p) > dryable(p)[0]                               # the water gives heat too


def test_switching_off_never_costs_steam():
    for hours in (1, 3, 7, 24, 168):
        q = night(hours)
        assert q["reheat"] < q["hold"]
    near(night(7)["t"], 88, 0.01)


def test_door_share_with_rising_pressure():
    assert door_share_pulse(5000) < door_share_pulse() < door_share(90)


def test_choked_flow_perfect_gas():
    """Steam at 97 % dryness against the perfect-gas formula with exponent 1.135 (dry saturated steam)."""
    g, r = critical_flow(400, 0.97)
    k, rho = 1.135, 1 / wet(400, 0.97).v
    near(r, (2 / (k + 1)) ** (k / (k - 1)), 0.01)
    near(g, math.sqrt(k * 400e3 * rho) * (2 / (k + 1)) ** ((k + 1) / 2 / (k - 1)), 0.01)
