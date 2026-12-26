"""Chapter 44: the owner's numbers, hand values and second routes."""
import math
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch44_cost as co  # noqa: E402
import ch44_safety as sa  # noqa: E402
import ch44_service as se  # noqa: E402
from steam import liquid, saturated  # noqa: E402


def test_owner_values_reproduced():
    q = co.quantities()
    lcc, yearly = co.life_cycle()
    for mine, key in ((q["ratio"], "mean_to_design_day_ratio"), (q["water_plant"], "water_plant_energy_design_day"),
                      (q["day"], "electric_energy_design_day"), (q["year"], "electric_energy_per_year"),
                      (q["raw"], "raw_water_per_year"), (q["salt"], "salt_per_year"), (yearly, "running_cost_per_year"),
                      (co.factor(0.08, 20), "present_worth_factor"), (lcc, "life_cycle_cost")):
        assert mine == pytest.approx(co.d(key), rel=1e-3)


def test_factor_year_by_year():
    assert co.factor(0.08, 20) == pytest.approx(sum(1.08 ** -k for k in range(1, 21)))
    money = 1.0 * co.factor(0.08, 20)                    # an account that pays 1 a year is empty after 20 years
    for _ in range(20):
        money = money * 1.08 - 1
    assert abs(money) < 1e-9


def test_expansion_in_small_steps():
    """Net work of hot water expanding, by adding p dv along the isentrope instead of energy differences."""
    p1, p0 = co.d("generator_pressure"), sa.PATM
    s1 = saturated(p=p1).sf
    n, work, p_old, v_old = 4000, 0.0, p1, saturated(p=p1).vf
    for k in range(1, n + 1):
        p = p1 * (p0 / p1) ** (k / n)
        s = saturated(p=p)
        v = s.vf + (s1 - s.sf) / (s.sg - s.sf) * (s.vg - s.vf)
        work += (p + p_old) / 2 * (v - v_old)
        p_old, v_old = p, v
    work -= p0 * (v_old - saturated(p=p1).vf)
    assert sa.expansion(p1, "water")[1] == pytest.approx(work, rel=2e-3)


def test_compressed_water_against_if97():
    """The compressibility formula against densities of IF97."""
    v0, v1 = liquid(101.325, 20).v, liquid(101.325 + 1000, 20).v
    assert (v0 - v1) / v0 / 1e6 == pytest.approx(sa.WATER_COMPRESSIBILITY, rel=0.03)


def test_bent_doors_by_adding_rings():
    """The plate equation of chapter 34, added up over 2000 rings, against the mean deflection 1/2 - c/6."""
    nu, a, n = 0.3, co.d("door_gasket_diameter") / 2000, 2000
    p, e, t = 0.39e6, sa.E_COLD * 1e6, co.d("door_thickness_nominal") / 1000
    stiff = e * t ** 3 / 12 / (1 - nu ** 2)
    radii = [(k + 0.5) * a / n for k in range(n)]
    shift = sum(p * (a * a - r * r) * ((5 + nu) / (1 + nu) * a * a - r * r) / 64 / stiff * 2 * math.pi * r * a / n for r in radii)
    assert sa.bent_doors(0.39) == pytest.approx(2 * 0.5 * p * shift, rel=1e-3)


def test_water_test_energy_as_in_the_revised_vessel():
    """Same case (new door, cold steel) as companion/revised_vessel, which adds up its own plate."""
    v, p = co.d("chamber_volume"), 0.39
    assert sa.bent_doors(p) == pytest.approx(co.read("revised_vessel", "door_energy_test_day"), rel=0.01)
    total = sa.compressed_water(v, p * 1e6) + sa.bent_doors(p) + sa.stretched_shell(v, p)
    assert total == pytest.approx(co.read("revised_vessel", "water_test_energy_with_doors"), rel=0.01)


def test_quiet_month_line():
    a, b, _ = co.line_of_day()
    y = co.record()
    assert y[5] / co.UNITS[5] == pytest.approx((a + b * co.UNITS[5]) / co.UNITS[5], rel=0.01)


def test_bypass_hour_by_hour():
    total = sum(0.1 / 8760 * (1.0 if h < 168 else 0.01) for h in range(8760))
    assert sa.bypassed(0.1, 0.01, 168 / 8760) == pytest.approx(total)


def test_reserve_by_random_play():
    stops, hours = se.simulated(6000, 8, 4, 20000)
    _, _, a, b = se.interruptions(6000, 8, 4)
    assert stops == pytest.approx(a, rel=0.03) and hours == pytest.approx(b, rel=0.05)


def test_catch_up_hour_by_hour():
    load, cap = 39.259 / 24, 54.645 / 24
    waiting, h = 0.0, 0
    while h < 24 or waiting > 0:
        waiting = max(0.0, waiting + load - (cap if h >= 24 else 0))
        h += 1
    assert (h - 24) / 24 == pytest.approx(se.catch_up(1, 39.259, 54.645), abs=0.05)


def test_group_against_design_and_states():
    u = 24 / 1524
    assert 1 - se.at_least(4, 5, u, 0.05) == pytest.approx(co.d("sterilizer_group_availability"), rel=1e-4)
    p = 0.0                                             # every state of 4 machines, no common cause
    for state in range(16):
        up = bin(state).count("1")
        if up < 3:
            p += (1 - u) ** up * u ** (4 - up)
    assert se.at_least(3, 4, u, 0.0) == pytest.approx(p)


def test_poisson_stock_by_random_play():
    rng, ok = random.Random(3), 0
    for _ in range(4000):
        t, n = rng.expovariate(0.4), 0
        while t < 8:
            n, t = n + 1, t + rng.expovariate(0.4)
        ok += n <= 6
    assert ok / 4000 == pytest.approx(se.poisson_stock(3.2, 0.95)[1], abs=0.015)


def test_energy_line_and_fit():
    a, b, _ = co.line_of_day()
    assert a + b * co.d("units_design_day") == pytest.approx(co.d("electric_energy_design_day"), rel=1e-4)
    fa, fb, s = co.fit([1, 2, 3, 4], [3, 5, 7, 9])
    assert (fa, fb) == pytest.approx((1, 2)) and s < 1e-9


def test_economic_life():
    best = min(range(1, 60), key=lambda n: co.yearly_equivalent(co.PRICE, co.FIRST, co.GROWTH, n))
    assert abs(best - math.sqrt(2 * co.PRICE / co.GROWTH)) < 1


def test_full_loads_against_the_cycle_program():
    """Steam of an almost empty carriage from the design program of chapter 19, against our share formula."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "design"))
    import design_cycle

    class Box(dict):
        def assume(self, k, v, *_):
            self[k] = v["expected"] if isinstance(v, dict) else v
            return self[k]

        def compute(self, k, v, *_):
            self[k] = v
            return v
    keys = ("exposure_temperature chamber_units door_mass room_temperature exposure_pressure chamber_volume "
            "jacket_inside_diameter jacket_wall_nominal chamber_inside_length door_gasket_diameter atmospheric_pressure "
            "raw_water_temperature_summer").split()
    b = Box({k: co.d(k) for k in keys})
    design_cycle.cycle(b)
    assert b["steam_per_cycle"] == pytest.approx(co.d("steam_per_cycle"), rel=1e-3)
    b = Box({k: co.d(k) for k in keys})
    b["chamber_units"] = 1e-6
    design_cycle.cycle(b)
    assert co.proposals()["fixed_steam"] == pytest.approx(b["steam_per_cycle_chamber"], rel=0.05)


def test_shorter_exposure():
    f4, f3 = sa.slow_instrument(4), sa.slow_instrument(3)
    assert 0.6 < 1 - f3 / f4 < 0.75
    assert co.proposals()["usd"]["exposure"] < 0.001 * co.d("running_cost_per_year")


def test_answers():
    import ch44_answers as an
    t, u = an.test_interval(0.02, 2 / 8760)
    total = lambda x: 0.02 * x / 2 + 2 / 8760 / x                                    # noqa: E731
    assert total(t) == pytest.approx(u) and total(t) < min(total(1.1 * t), total(0.9 * t))
    assert an.rising_factor(0.08, 0.03, 20) == pytest.approx(sum((1.03 / 1.08) ** k for k in range(1, 21)))


def test_pump_purchase_turns_with_the_revised_values():
    """Second route: hydraulic power is the same for both pumps, so save the difference of two electric powers."""
    import ch44_answers as an
    worth = {}
    for name, (p, h, eta) in an.pump_cases().items():
        water = p * eta
        year = (p - water / 0.65) * h * co.d("mean_to_design_day_ratio") * co.DAYS
        assert an.pump_saving(p, h, eta)[1] == pytest.approx(year, rel=1e-3)
        worth[name] = year * co.PE * co.factor(0.08, 10)
    assert worth["first design"] < 900 < worth["revised"]


def test_years_with_the_revised_cycle():
    """Against chapter 20, which counts whole loads only."""
    load0 = 219 * 1.25 * 1.1 / 6.8
    cap = 4 * co.d("cycles_per_sterilizer_day") * 56 / co.read("revised_steam", "sterilizer_occupied_time")
    assert se.years_to_full(load0, cap, 0.02) == pytest.approx(co.read("revised_steam", "years_until_four_are_too_few"), abs=0.2)


def test_catch_up_with_the_revised_cycle():
    cap = 4 * co.d("cycles_per_sterilizer_day") * 56 / co.read("revised_steam", "sterilizer_occupied_time")
    w = co.d("cycles_design_year_mean")
    waiting, days = w, 0                                                     # second route: day by day
    while waiting > cap - w:
        waiting, days = waiting - (cap - w), days + 1
    assert days + waiting / (cap - w) == pytest.approx(se.catch_up(1, w, cap)) == pytest.approx(3.06, abs=0.01)
    assert cap < 54
