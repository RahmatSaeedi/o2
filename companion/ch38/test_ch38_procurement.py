"""Chapter 38 against hand calculations and second routes."""
import math
import pathlib
import random
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ch38_bids as B        # noqa: E402
import ch38_quality as Q     # noqa: E402

near = pytest.approx


def test_same_basis_by_hand():
    t, m = B.same_basis(B.OFFERS["A"])
    assert t == 44 + 14 + 2 + 10
    assert m == near(8.6 + 50.2 * 112 / 2162 + 1.641 * 70 / 60, abs=2e-3)


def test_duty_reproduces_the_design():
    assert B.duty(B.D("sterilizer_occupied_time")) == B.D("sterilizers_duty")
    assert B.longest_time(4) == near(4 * 900 * 0.85 / 54)
    assert B.duty(56.6) == 4 and B.duty(56.7) == 5


def test_offer_a_fails_without_the_margin_too():
    """Second route: the clock schedule knows arrivals and queues, not the factor 0.85."""
    assert 54 * 70 > 4 * 900
    end4, queue4, _ = B.day_end(70, 4)
    end_b, queue_b, _ = B.day_end(56, 4)
    assert end4 > 25 and queue4 > 2 * queue_b
    assert end_b == near(B.D("schedule_last_load_end"), rel=1e-3)


def test_cost_year_by_year():
    """Second route for the present worth: add twenty discounted years one by one."""
    for k in "ABC":
        c = B.cost(k)
        assert c["total"] == near(c["first"] + sum(c["year"] / 1.08 ** n for n in range(1, 21)))


def test_order_of_offers():
    paper = {k: B.cost(k, False) for k in "ABC"}
    true = {k: B.cost(k) for k in "ABC"}
    assert min(paper, key=lambda k: paper[k]["total"]) == "A"
    assert min(true, key=lambda k: true[k]["total"]) == "B"
    assert true["A"]["first"] > true["B"]["first"] and true["A"]["year"] > true["B"]["year"]


def test_equal_cost_year():
    f, n = B.years_to_equal(B.cost("C"), B.cost("B"), 0.08)
    assert f == near(19000 / (B.cost("C")["year"] - B.cost("B")["year"]))
    assert B.cost("C", years=n)["total"] == near(B.cost("B", years=n)["total"])


def test_worth_matches_the_design():
    assert B.worth(0.08, 20) == near(B.D("present_worth_factor"), rel=1e-4)


def test_score_turns_when_a_third_offer_comes():
    p, t = {"A": 407, "C": 351, "B": 370}, {"A": 70, "C": 78, "B": 85, "Z": 40}
    a, b = B.score(p, t), B.score(dict(p, Z=280), t)
    assert a["C"] > a["B"] > a["A"] and b["C"] < b["B"]


def test_pressure_setting():
    assert B.gauge_at_sea_level() == near(304.2 - 101.325, abs=0.1)
    assert B.true_temperature(B.D("exposure_pressure_gauge")) == near(134, abs=0.01)


def test_evacuation_reproduces_the_design():
    assert B.evacuation_time(B.D("vacuum_pump_capacity_needed")) == near(B.D("evacuation_time"), rel=1e-3)


def test_poisson_by_counting():
    rng, n = random.Random(1), 100000
    over = sum(sum(1 for _ in range(200) if rng.random() < 0.7 / 200) > 2 for _ in range(n // 10))
    assert over / (n // 10) == near(B.poisson_more_than(2, 0.7), abs=0.006)


def test_inspection_limit():
    p = Q.least_flaw_probability(60, 0.95, 14000, 600)
    without, with_test = p * 14000, 60 + p * (0.95 * 600 + 0.05 * 14000)
    assert without == near(with_test)


def test_sample_by_drawing():
    rng = random.Random(2)
    clean = sum(all(x >= 6 for x in rng.sample(range(120), 10)) for _ in range(20000)) / 20000
    assert clean == near(Q.pass_probability(120, 6, 10), abs=0.012)
    assert Q.pass_probability(120, 6, 47) <= 0.05 < Q.pass_probability(120, 6, 46)


def test_plate_reproduces_the_design():
    ca = B.D("chamber_corrosion_allowance")
    assert Q.allowed_outside(8 - ca, 8) == near(B.D("chamber_allowed_external_pressure"), rel=1e-4)
    t = B.D("chamber_wall_external_pressure")
    assert Q.allowed_outside(t, t + ca) == near(B.D("chamber_design_external_pressure"), rel=1e-4)


def test_yielding_against_chapter_34():
    """Same published parabola, programmed twice: checks the arithmetic only."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "ch34"))
    from ch34_vessel import johnson
    for t in (6.31, 7.0):
        do = 952 + 2 * t
        assert Q.allowed_with_yield(t, t + 1)[2] == near(johnson(t, do, B.D("chamber_inside_length"), 150, B.D("chamber_elastic_modulus"))[3] / 3, rel=1e-6)
    need = Q.plate_with_yield()
    assert 7.31 < need < 7.40 and Q.allowed_with_yield(need - 1, need)[2] == near(0.40132, rel=1e-4)


def test_six_cycles_are_enough():
    u = [math.sqrt(0.025 / n + 0.03 ** 2) for n in range(1, 9)]
    assert next(n for n, x in enumerate(u, 1) if 2 * x < 0.15) == 6


def test_skid_uncertainty_by_moving_each_reading():
    base = Q.skid(1.25, 16, 0.80, 500, 0.7)
    moved = [Q.skid(1.25 * 1.02, 16, 0.80, 500, 0.7), Q.skid(1.25, 16.5, 0.80, 500, 0.7), Q.skid(1.25, 16, 0.81, 500, 0.7)]
    second = math.sqrt(sum((m["a"] / base["a"] - 1) ** 2 for m in moved))
    ur = Q.skid_uncertainty(base["ndp"], 16)[1]
    assert second == near(ur, rel=0.03)
    assert 1 - base["a"] / B.D("membrane_water_permeability") < 2 * ur


def test_energy_of_air_by_steps():
    """Second route: add p dV of an adiabatic expansion in small steps."""
    p, v, work = 429 + Q.ATM, 0.957, 0.0
    k = p * v ** 1.4
    while k / v ** 1.4 > Q.ATM:
        work += k / (v + 5e-5) ** 1.4 * 1e-4
        v += 1e-4
    assert work == near(Q.energy_gas(429, 0.957), rel=2e-3)


def test_category_of_the_table():
    assert Q.pv_bar_litre(B.D("chamber_volume")) == near(3 * 956.91)
    assert Q.category(3, 957) == "III" and Q.category(3, 171) == "II" and Q.category(3, 16) == "article 4(3)"


def test_factory_result_by_hand():
    r = Q.factory_steam()
    assert r["mean"] == near(12.8)
    assert r["s"] == near(math.sqrt((.01 + .04 + 0 + .01 + .04) / 4))
    assert r["shift"] == near(50.2 * 5 / 2162, abs=1e-4)
    assert r["y"] - r["U"] > 12.4


def test_conformity_by_drawing():
    rng, r = random.Random(3), Q.factory_steam()
    share = sum(rng.gauss(7.31, 0.05) >= B.D("chamber_wall_required") for _ in range(40000)) / 40000
    assert share == near(Q.phi((7.31 - B.D("chamber_wall_required")) / .05), abs=0.01)


def test_leak_is_the_gas_law():
    n = 130 * 0.95691 / (8.314 * 295.15)
    assert Q.leak_mass(0.13) == near(n * 28.96, rel=1e-3)


def test_skid_reproduces_the_design_winter():
    """The winter feed pressure of the design (element by element) against one mean driving pressure."""
    a = B.D("membrane_water_permeability") * B.D("membrane_water_ageing") * Q.tcf(10)
    ndp = 1200 / 64.8 / a
    pi = B.D("raw_osmotic_pressure") / B.D("raw_tds") * (875.43 + 2348.7) / 2 * 283.15 / 298.15
    assert ndp + pi + B.D("first_pass_pressure_drop") / 2 == near(B.D("first_pass_feed_pressure_winter"), rel=0.06)


def test_revised_cycle_on_one_basis():
    t, need, n = B.revised("B")
    assert (t, n) == (near(58.75), 5) and need == near(B.read("revised_steam", "sterilizers_needed_design_day"), rel=1e-4)
    assert B.revised("A")[0] == near(72.75) and B.revised("A")[2] == 6 and B.revised("C")[2] == 5
    assert 54 * 70.8 / 765 < 5 < 54 * 72.75 / 765
    assert B.cost_with("A", 5) == near(5 * 62000 + 23000 + 9.8181 * (17743 + 12500), rel=1e-4)


def test_cold_doors_against_the_revised_vessel():
    """Second route: closed formula of the simply supported plate in companion/revised_vessel, scaled with pressure squared."""
    assert Q.energy_doors(429, True) * 1000 == near(B.read("revised_vessel", "door_energy_test_day") * 1.1 ** 2, rel=5e-3)


def test_jacket_test_outside_pressure():
    p = B.D("chamber_test_pressure") + (B.D("atmospheric_pressure") - 10) / 1000
    assert p == near(B.read("revised_vessel", "jacket_test_outside_pressure_evacuated"), abs=1e-4)


def test_jacket_test_against_the_thinnest_wall():
    """The European second term (480 kPa) passes the allowed pressure of the 7.6 mm wall in stage 2; the first term does not."""
    allowed = B.read("revised_vessel", "chamber_allowed_external_pressure_test_day")
    assert Q.allowed_with_yield(7.6, 7.6)[2] == near(allowed, abs=5e-3)
    assert Q.outside_in_jacket_test(390, 90.75) == 390
    assert Q.outside_in_jacket_test(429, Q.ATM, 10) / 1000 < allowed < Q.outside_in_jacket_test(480, Q.ATM, 10) / 1000
