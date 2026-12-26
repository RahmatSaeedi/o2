"""Chapter 28: every published value again with this chapter's program, and hand checks."""
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import ch28_checks as C  # noqa: E402
import ch28_model as M  # noqa: E402
import ch28_sizing as S  # noqa: E402
from ch28_model import D  # noqa: E402

near = lambda x, rel=1e-3: pytest.approx(x, rel=rel)  # noqa: E731


def test_need_is_the_sum_of_the_uses_and_of_the_hours():
    use, day = S.needs()
    assert day == near(D("permeate_design_day"))
    assert sum(D("permeate_hourly_demand")) == near(day)


@pytest.mark.parametrize("case, day, train, n", [("", 20.626, 1.2, 9), ("_low", 10.828, .7, 6), ("_high", 30.134, 1.7, 12)])
def test_train_and_elements(case, day, train, n):
    assert D("permeate_design_day" + case) == near(day)
    assert S.up(day / D("first_pass_run_hours"), .1) == train == D("first_pass_permeate_flow" + case)
    assert S.up(train * 1000 / D("first_pass_design_flux") / M.AREA, 3) == n == D("first_pass_elements" + case)


@pytest.mark.parametrize("site", ["", "_kabul"])
def test_recovery_and_softened_water(site):
    lim = S.silica_limit(site)
    assert lim == near(D("first_pass_recovery_limit" + site))
    assert S.down(lim, .05) == D("first_pass_recovery" + site)
    w, cf = S.softened(site), 1 / (1 - S.down(lim, .05))
    si = D("raw_silica" + site)
    assert sum(w.values()) + si == near(D("softened_tds" + site))
    assert S.osmotic(w, si) == near(D("softened_osmotic_pressure" + site))
    assert si * cf == near(D("concentrate_silica" + site))
    r = S.raw(site)
    index = S.langelier(r["calcium"] * cf, r["bicarbonate"] * cf, (sum(r.values()) + si) * cf, D("raw_ph" + site) + math.log10(cf))
    assert index == near(D("concentrate_langelier_without_softener" + site))


def test_element_constants():
    assert M.SHEET["A"] == near(D("membrane_water_permeability"))
    assert M.SHEET["B"] == near(D("membrane_salt_permeability"))


@pytest.mark.parametrize("site", ["", "_kabul"])
def test_projection_reproduces_the_design(site):
    w, s = S.project(site), S.project(site, "summer")
    fresh = S.feed_mix(site)[1]
    for value, key in ((w["p"], "feed_pressure_winter"), (s["p"], "feed_pressure_summer"), (w["drop"], "pressure_drop"),
                       (w["cp"], "permeate_tds_winter"), (s["cp"], "permeate_tds"), (w["cc"], "concentrate_tds"),
                       (w["c"], "feed_tds"), (w["fresh"], "feed_flow"), (w["waste"], "concentrate_flow"),
                       (1 - s["cp"] / fresh, "rejection_system")):
        assert value == near(D(f"first_pass_{key}{site}")), key
    if site:
        assert w["recycle"] == D("first_pass_recycle_flow_kabul") == 0
    else:
        assert w["recycle"] == near(D("first_pass_recycle_flow"))
        assert w["first"] == near(D("first_pass_flux_first_element"))
        assert w["last"] == near(D("first_pass_flux_last_element"))


def test_day_balance():
    _, day = S.needs()
    y, back = D("first_pass_recovery"), D("second_pass_concentrate_design_day")
    assert day / y - day == near(D("first_pass_concentrate_design_day"))
    assert day / D("first_pass_permeate_flow") == near(D("first_pass_run_hours_design_day"))
    assert (day / y - back) / (day - back) == near(D("raw_water_per_unit_of_permeate"))
    assert D("permeate_design_day") / .6 * .4 == near(D("first_pass_concentrate_design_day_kabul"))


def test_salt_is_conserved():
    r = S.project()
    fresh = S.feed_mix()[1]
    assert r["fresh"] * fresh == near(r["waste"] * r["cc"] + r["qp"] * r["cp"], 1e-5)


def test_slices_agree_with_whole_elements():
    for season, t in (("winter", 10), ("summer", 26)):
        r = S.project(season=season)
        g = M.fine(r["q"], r["c"], r["p"], t)
        assert g["qp"] == near(r["qp"], 2e-3)
        assert g["cp"] == near(r["cp"], 5e-3)


def test_limits():
    r = S.project(age_b=1e-9)                                # no salt permeability: no salt in the permeate
    assert r["cp"] < 1e-5
    assert r["cc"] == near(S.feed_mix()[1] / .3, 1e-5)
    j = 1.2e3 / 64.8                                         # hand estimate of the winter pressure
    assert j / (M.SHEET["A"] * M.tcf(10) * .8) == near(1.0230)


def test_the_project_array_breaks_the_guide_and_a_single_line_does_not():
    two, line = S.project(), S.project(array=(1, 1, 1))
    assert two["least"] < 0.7 and two["ymax"] > 0.19
    assert line["least"] == near(0.70) and line["ymax"] < 0.17
    assert line["drop"] < 0.34
    assert S.project(recycle=C.least_recycle((2, 1)))["least"] == near(0.70)


def test_carbon_dioxide_ph():
    assert C.permeate_ph(61.017, 44.01) == pytest.approx(6.35)


def test_the_tank_cannot_give_back_more_salt_than_it_gets():
    for season in ("winter", "summer"):
        r = C.tank(season)
        came = D("permeate_design_day") * r["cp"]
        # in: permeate; out: uses and losses at the tank value, dialysis water almost without salt, concentrate of pass 2
        used = (D("permeate_design_day") - r["back"] - 10.08) * r["tank"] + 10.08 * .03 * r["tank"]
        assert came == near(used + r["back"] * r["c2"], 2e-3)
        assert r["c2"] < D("second_pass_concentrate_tds")
        assert r["back"] * r["c2"] < came


def test_a_held_pressure_returns_the_design_point():
    r = C.held(D("first_pass_feed_pressure_winter"), 10)
    assert r["qp"] == near(1.2) and r["Y"] == near(.70)
    assert C.held(D("first_pass_feed_pressure_winter"), 26, age_a=1.0, age_b=1.0)["Y"] > .8


def test_kabul_stage_one_needs_recycle():
    assert S.project("_kabul")["least"] < .7 < S.project("_kabul", array=(1, 1, 1))["least"]


def test_revised_silica_by_hand():
    """The film factor put into the chapter's own relation gives the revised ratios of Herat."""
    from bookdata import read
    b, back = read("revised_water", "silica_polarisation_factor"), 1.55 * (1 / .85 - 1)
    for y, key in ((.70, "silica_wall_ratio_design"), (.65, "silica_wall_ratio_first_winter")):
        wall = b * D("raw_silica") * (1 - back * y / 1.2) / (1 - y)
        assert wall / S.solubility(10) == near(read("revised_water", key), rel=5e-3)


def test_revised_silica_of_kabul_has_a_smaller_factor():
    """Kabul has no recycle: a lower recovery sends more water past the last element, and ln(factor) ~ flow^-0.875."""
    from bookdata import read
    b, back, q = read("revised_water", "silica_polarisation_factor_kabul"), 1.55 * (1 / .85 - 1), 1.2 / 9 / 2
    for y, key in ((.60, "design"), (.55, "first_winter")):
        mean = [1.2 * (1 / x - 1) + q for x in (.60, y)]           # m3/h, middle of the last element
        factor = math.exp(math.log(b) * (mean[0] / mean[1]) ** .875)
        wall = factor * D("raw_silica_kabul") * (1 - back * y / 1.2) / (1 - y)
        assert wall / S.solubility(8) == near(read("revised_water", f"silica_wall_ratio_{key}_kabul"), rel=5e-3)
