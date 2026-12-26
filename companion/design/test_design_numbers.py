"""Hand calculations and balances that must close. Run: python -m pytest companion/design -q"""
import json
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import design_all  # noqa: E402
import design_cycle  # noqa: E402
import design_membrane as m  # noqa: E402
import design_service  # noqa: E402
import design_vessel as v  # noqa: E402
import steam  # noqa: E402
from design_base import atmosphere_kpa, friction_factor, tidy  # noqa: E402

near = pytest.approx


@pytest.fixture(scope="module")
def herat():
    return design_all.design()


@pytest.fixture(scope="module")
def kabul(herat):
    return design_all.design("kabul", fixed=herat)


@pytest.fixture(params=["herat", "kabul"])
def b(request):
    return request.getfixturevalue(request.param)


def test_atmosphere():
    # standard-atmosphere tables: 89.875 kPa at 1000 m, 79.495 kPa at 2000 m
    assert atmosphere_kpa(1000) == near(89.875, rel=2e-4)
    assert atmosphere_kpa(2000) == near(79.495, rel=2e-4)


def test_charge_balance(b):
    assert abs(b["raw_charge_balance_error"]) < 1.0


def test_workload_by_hand(herat):
    assert herat["cases_per_day"] == 14 * 4 + 10
    assert herat["units_per_day"] == near(66 * 2.5 + 800 * 0.85 * 0.05 + 20)
    assert herat["units_design_day"] == near(219 * 1.02 ** 10 * 1.25 * 1.1)
    assert sum(herat["arrival_profile"]) == near(1.0)


def test_dialysis_profile_sums(herat):
    assert sum(herat["dialysis_hourly_profile"]) == near(24 * 3 * 0.140)
    assert herat["dialysis_water_design_day"] == near(10.08)


def test_admission_energy_balance():
    s1, s2, h = steam.saturated(p=10), steam.saturated(p=304.2), steam.wet(400, 0.97).h
    total, fill, cond = design_cycle.admission(0.9, 10, 304.2, h, 5000)
    gain = 0.9 / s2.vg * (s2.hg - 304.2 * s2.vg) - 0.9 / s1.vg * (s1.hg - 10 * s1.vg)
    assert total * h == near(gain + cond * s2.hf + 5000)
    assert total == near(fill + cond)
    # rough hand value: 5000 kJ / 2170 kJ/kg = 2.3 kg, plus 1.4 kg of fill
    assert 3.3 < total < 4.2


def test_cycle_minutes_carry_the_steam(herat):
    assert sum(design_cycle.cycle_minutes(herat)) / 60 == near(herat["steam_per_cycle_chamber"])
    assert len(design_cycle.cycle_minutes(herat)) == herat["sterilizer_occupied_time"]


def test_schedule(herat):
    s = herat["schedule_start_minutes"]
    assert len(s) == herat["cycles_design_day"]
    assert min(y - x for x, y in zip(s, s[1:])) >= herat["start_interval"]
    assert herat["schedule_most_running"] <= herat["sterilizers_duty"]
    # steam of the day = cycles x chamber steam + jackets for 17 hours
    day = len(s) * herat["steam_per_cycle_chamber"] + 4 * herat["jacket_steam_flow"] * 17
    assert sum(herat.minutes) / 60 == near(day)


def test_generator(b):
    assert 2 * b["generator_capacity"] >= b["steam_all_running_mean"]
    assert b["generator_flash_needed"] < b["generator_flash_reserve"]
    # dissolved solids: what enters with the feed leaves with the blowdown
    assert b["feed_water_design_day"] * b["feed_water_tds"] == near(b["blowdown_design_day"] * 500, rel=1e-6)
    assert b["makeup_water_design_day"] == near(
        b["steam_design_day"] * (1 - b["condensate_return_fraction"]) + b["blowdown_design_day"])
    # ion balance of the make-up; coupling with the membrane plant has settled
    assert b["makeup_water_design_day"] * b["first_pass_permeate_tds"] == near(
        b["blowdown_design_day"] * 500, rel=1e-4)


def test_pipe_friction():
    assert friction_factor(1000, 0) == near(0.064)
    assert friction_factor(1e5, 0) == near(0.018, rel=0.02)          # Moody chart


def test_membrane_reproduces_datasheet():
    a, s = m.from_datasheet(7.2, 9.1, 0.995, 1.55, 2000, 0.15)
    pi = 2 * 0.93 * 8.314462618 * 298.15 / 58.44 / 1e6
    r = m.train(9.1 / 24 / 0.15, 2000, 1.55, 25, [1], 1, 7.2, a, s, pi, 1, 1, 0)
    assert r["permeate"] * 24 == near(9.1, rel=0.03)
    assert r["tds"] == near(10, rel=0.05)


def test_membrane_balances():
    r = m.operate(1.2, 0.7, 830, 10, [2, 1], 3, 7.2, 38.7, 0.22, 5.8e-5, 0.8, 1.5, 0.05)
    assert r["fresh"] == near(r["permeate"] + r["waste"])
    assert r["fresh"] * 830 == near(r["permeate"] * r["tds"] + r["waste"] * r["concentrate_tds"], rel=1e-4)
    assert r["feed"] == near(r["permeate"] + r["concentrate"], rel=1e-6)
    # mean-value hand check: flux 18.5 / (38.7 x 0.8 x 0.585) = 1.02 MPa, plus about 0.15 osmotic and pipe
    assert r["pressure"] == near(1.2, rel=0.08)


def test_plant_water_balance(b):
    used = (b["makeup_water_design_day"] / 1000 + b["rinse_water_design_day"] + b["dialysis_water_design_day"])
    lost = b["permeate_design_day"] * 0.03 / 1.03
    assert b["softened_water_to_ro_design_day"] == near(used + lost + b["first_pass_concentrate_design_day"], rel=1e-9)
    assert b["raw_water_design_day"] == near(
        b["softened_water_to_ro_design_day"] + b["softened_water_process_design_day"]
        + b["softener_waste_design_day"] + b["filter_backwash_design_day"])


def test_silica_stays_dissolved(b):
    assert b["concentrate_silica"] * b["design_polarisation_factor"] <= b["silica_solubility_winter"]


def test_train_capacity_and_tank(b):
    assert b["first_pass_run_hours_design_day"] < 24
    assert 0.85 * b["permeate_tank_volume"] >= b["tank_balancing_volume"] + b["tank_reserve_volume"] - 1e-9


def test_vessel_by_hand(herat):
    assert herat["chamber_volume"] == near(math.pi / 4 * 0.95 ** 2 * 1.35)
    assert herat["chamber_wall_internal_pressure"] == near(0.3 * 476 / (115 * 0.85 - 0.18), rel=1e-6)
    assert herat["door_thickness_required"] == near(1000 * math.sqrt(0.09 / 115) + 1)
    assert herat["door_load_design"] == near(0.3e3 * math.pi / 4)
    assert herat["chamber_allowed_external_pressure"] > herat["chamber_test_pressure"]
    # bending stress of the simply supported plate: (3 (3 + nu) / 8) P (a / t)^2 < 1.5 S
    assert 1.2375 * 0.3 * (500 / 29) ** 2 < 1.5 * 115
    # short-cylinder formula by hand, t = 7, D = 968, L = 1350 mm
    k = 7 / 968
    assert v.shell_collapse(7, 968, 1350, 186000) == near(2.42 * 186000 * k ** 2.5 / (0.93174 * (1350 / 968 - 0.45 * k ** 0.5)), rel=1e-3)
    assert herat["door_load_operating"] == near(herat["exposure_pressure_gauge"] * math.pi / 4)


def test_availability():
    assert design_service.k_of_n(1, 1, 0.1, 0.05) == near(0.1)
    assert design_service.k_of_n(1, 2, 0.1, 0.0) == near(0.01)
    assert design_service.k_of_n(4, 5, 0.1, 0.0) == near(1 - 0.9 ** 5 - 5 * 0.1 * 0.9 ** 4)


def test_kabul_moves_the_same_equipment(herat, kabul):
    for key in ("first_pass_elements", "second_pass_elements", "generator_capacity", "permeate_tank_volume",
                "softener_resin_volume", "chamber_wall_nominal", "sterilizers_total"):
        assert herat[key] == kabul[key], key
    assert kabul["exposure_pressure"] == herat["exposure_pressure"]
    assert kabul["exposure_pressure_gauge"] > herat["exposure_pressure_gauge"]


def test_published_file_is_current(herat):
    with open(os.path.join(HERE, "expected", "handover.json"), encoding="utf-8") as fh:
        saved = json.load(fh)
    for key, row in herat.rows.items():
        assert saved[key]["value"] == tidy(row["value"]), key
