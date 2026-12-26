"""Chapter 16: every formula against a hand value or a second route."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ch16_demand as dem  # noqa: E402
import ch16_exposure as ex  # noqa: E402
from bookdata import read  # noqa: E402


def test_water_of_one_treatment_by_hand():
    """0.5 L/min x 60 min/h x 4 h = 120 L, plus 20 L of rinse."""
    dialysate, total = ex.water_of_one_treatment()
    assert dialysate == 120.0
    assert total == 140.0
    assert 3 * total / (2.0 * 7) == 30.0           # a week against a week of drinking


def test_uptake_ceiling_and_first_step_by_hand():
    """c_inf = c_d/phi, and the first session is c_inf (1 - exp(-K phi t/V))."""
    out, ceiling = ex.uptake_exact(10.0, 3)
    assert ceiling == 50.0
    hand = 50.0 * (1 - math.exp(-0.15 * 240 * 0.20 / 35.0))
    assert abs(out[0] - hand) < 1e-9
    assert abs(out[0] - 9.297) < 1e-3


def test_lumped_route_is_the_first_term_and_converges_to_the_exact_one():
    """Second route: holding c_p constant inside a session overshoots. Splitting the
    session into more and more steps makes the two routes meet."""
    lump = ex.uptake_lumped(10.0, 1)[0]
    assert abs(lump - 0.15 * 240 * 10.0 / 35.0) < 1e-12
    exact = ex.uptake_exact(10.0, 1)[0][0]
    assert lump > exact
    for steps in (10, 1000):
        c = 0.0
        for _ in range(steps):
            c += 0.15 * 240 / steps * (10.0 - 0.20 * c) / 35.0
        assert abs(c - exact) < 6.0 / steps


def test_uptake_never_passes_the_ceiling():
    out, ceiling = ex.uptake_exact(10.0, 400)
    assert out[-1] < ceiling
    assert abs(out[-1] - ceiling) < 1e-6
    assert all(b >= a for a, b in zip(out, out[1:]))
    assert out[20] > out[19]


def test_endotoxin_budget_by_hand():
    assert ex.endotoxin_offered(0.25, 120.0) == 30000.0
    assert ex.endotoxin_allowed() == 1400.0
    assert abs(1 - 1400.0 / 30000.0 - 0.95333) < 1e-5


def test_membrane_fraction_has_a_ceiling():
    """Whatever the solute, one session can strip at most K_D t of the dialysate, so
    the share of the OFFERED mass that can reach the blood is at most K_D t / V_d."""
    dialysate, _ = ex.water_of_one_treatment()
    assert abs(ex.CLEARANCE * 60 * ex.TREATMENT_TIME / dialysate - 0.30) < 1e-12
    # the mass kept after the first session is below that ceiling, because the pool
    # concentration rises and sends some of it back
    out, _ = ex.uptake_exact(10.0, 1)
    assert out[0] * ex.POOL_VOLUME < 0.30 * 10.0 * dialysate


def test_strict_reading_of_the_threshold_is_stricter():
    """5 EU/kg for the whole treatment, not per hour: 350 EU and 98.8 % retention."""
    strict = ex.ENDOTOXIN_THRESHOLD * ex.BODY_MASS
    assert strict == 350.0
    offered = ex.endotoxin_offered(0.25, 120.0)
    assert abs(1 - strict / offered - 0.98833) < 1e-5


def test_rejection_needed_by_hand():
    assert abs(ex.rejection_needed(58.0, 2.0) - (1 - 2 / 58)) < 1e-12
    assert ex.rejection_needed(0.5, 2.0) is None        # already below the limit


def test_softening_moves_the_charge_to_sodium():
    """The exchanged hardness appears as sodium with the SAME charge, not the same mass."""
    water = {"calcium": read("design", "raw_calcium"),
             "magnesium": read("design", "raw_magnesium"),
             "sodium": read("design", "raw_sodium")}
    soft = ex.softened(water, read("design", "raw_hardness"))
    before = water["calcium"] / 40.078 * 2 + water["magnesium"] / 24.305 * 2 + water["sodium"] / 22.990
    after = soft["calcium"] / 40.078 * 2 + soft["magnesium"] / 24.305 * 2 + soft["sodium"] / 22.990
    assert abs(after - before) < 1e-9
    assert abs(soft["sodium"] - 245.0) < 0.5


def test_profile_sums_to_the_day():
    prof = dem.hourly_profile(24, 3, 0.5, 20.0)
    assert abs(sum(prof) - dem.day_water(24, 3, 140.0)) < 1e-9
    assert abs(max(prof) - 0.72) < 1e-12
    assert prof[0] == 0.0 and prof[23] == 0.0


def test_design_numbers_are_reproduced():
    """This chapter OWNS these values: our own route must give them again."""
    _, per = ex.water_of_one_treatment()
    prof = dem.hourly_profile(24, 3, 0.5, 20.0)
    mine = {"dialysate_per_treatment": 120.0,
            "dialysis_water_per_treatment": per,
            "dialysis_treatments_design_day": 72,
            "dialysis_water_design_day": sum(prof),
            "dialysis_water_today": dem.day_water(24, 2, per),
            "dialysis_station_flow_total": 24 * 0.5 * 60 / 1000.0,
            "dialysis_water_design_day_low": dem.day_water(18, 2, per),
            "dialysis_water_design_day_high": dem.day_water(30, 3, per)}
    for key, value in mine.items():
        assert abs(value / read("design", key) - 1) < 1e-3, key
