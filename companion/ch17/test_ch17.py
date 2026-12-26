"""Chapter 17: hand calculations, second routes and the values of companion/design."""
import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from bookdata import read                                    # noqa: E402
import ch17_basis as basis                                   # noqa: E402
import ch17_cases as cases                                   # noqa: E402
import ch17_site as site                                     # noqa: E402
import ch17_trace as trace                                   # noqa: E402
import ch17_wells as wells                                   # noqa: E402


@pytest.mark.parametrize("suffix,height", [("", 920.0), ("_kabul", 1791.0)])
def test_owner_values_are_reproduced(suffix, height):
    assert site.pressure(height) == pytest.approx(read("design", "atmospheric_pressure" + suffix), rel=1e-3)
    w, si, ph = site.project_water(suffix)
    a = site.analysis(w, si, ph)
    for k in ("cation_charge", "anion_charge", "hardness", "alkalinity", "tds", "conductivity", "osmotic_pressure", "carbon_dioxide",
              "langelier_index"):
        assert a[k] == pytest.approx(read("design", f"raw_{k}{suffix}"), rel=1e-3), k
    assert a["charge_balance_error"] == pytest.approx(read("design", "raw_charge_balance_error" + suffix), abs=1e-3)


def test_pressure_two_routes_and_standard():
    for h in (0, 920, 1791, 5000):
        assert site.pressure(h) == pytest.approx(site.pressure_steps(h), rel=1e-6)
    assert site.pressure(5000) == pytest.approx(54.02, abs=.03)          # U.S. Standard Atmosphere: 540.2 hPa at 5 km
    assert site.from_sea_level(100.4, 0, 29) == pytest.approx(100.4)


def test_hand_values_of_the_analysis():
    w, si, ph = site.project_water("")
    a = site.analysis(w, si, ph)
    assert a["cation_charge"] == pytest.approx(2 * 58 / 40.078 + 2 * 30 / 24.305 + 124 / 22.99 + 4 / 39.098)
    doubled = site.analysis({k: 2 * v for k, v in w.items()}, 2 * si, ph)
    assert doubled["hardness"] == pytest.approx(2 * a["hardness"])
    assert doubled["conductivity"] < 2 * a["conductivity"]               # ions hinder each other


def test_wells():
    t = wells.table()
    assert len(t) == 186
    assert all(abs(r["charge_balance_error"]) < 5 for r in t)
    assert sum(not .7 < r["ratio"] < 1.3 for r in t) == 5
    assert wells.samples_needed(.1, .9) == 22 and wells.samples_needed(.1, .95) == 29
    assert wells.quantile([1, 2, 3], .5) == 2


def test_requirement_and_test():
    assert basis.temperature_factor(25) == pytest.approx(1)
    assert 20 * basis.temperature_factor(10) * .8 == pytest.approx(9.35, abs=.01)
    design = 1200 / 64.8 / (38.697 * .5844 * .8)
    highest, reading = basis.test_pressure(design, 10, .8, 22, 0)
    assert highest == reading == pytest.approx(1200 / 64.8 / (38.697 * .9021), rel=1e-3)     # new elements at 22 C
    assert read("design", "first_pass_permeate_flow") < read("design", "first_pass_feed_flow")  # the test can be run
    # the same permeability, seen by the element-by-element model of the project
    r = cases.state(22, 1.0, 1.0)
    wall = basis.wall_concentration() * read("design", "softened_osmotic_pressure") / read("design", "softened_tds")
    assert r["pressure"] - r["drop"] / 2 - .05 - wall == pytest.approx(highest, rel=.02)
    assert basis.relative_uncertainty(.02, .5, .02, 22)[0] == pytest.approx(math.sqrt(.02 ** 2 + .0174 ** 2 + .02 ** 2), rel=.01)
    assert basis.lethality(131.1, 1) == pytest.approx(10)


def test_margins():
    assert basis.design_units() == pytest.approx(read("design", "units_design_day"), rel=1e-4)
    base, one, low, high = basis.swings()
    assert read("design", "units_design_day_low") < low < base < high < read("design", "units_design_day_high")
    assert basis.years_to_full(2, 1, .02) == pytest.approx(math.log(2) / math.log(1.02))
    assert basis.proof_time(1, .9) == pytest.approx(2.30, abs=.005)      # NIST handbook table: 2.30


def test_heat_of_the_doors():
    csd = basis.heat_to_rooms()[0]
    assert csd[3] == pytest.approx(54 * 207.3 * 44 / 57600, rel=1e-3)
    hot, loads = basis.busiest_hour()
    assert loads == pytest.approx(240 / 56) and hot > sum(csd)


def test_no_stream_is_forgotten():
    """The raw water of the design is the sum of the streams: this finds a lost stream, not a wrong one."""
    for s in ("", "_kabul"):
        q, out = basis.water_balance(s)
        assert sum(out.values()) == pytest.approx(q, rel=1e-3)


def test_cases_meet_the_project():
    assert cases.state(10)["pressure"] == pytest.approx(read("design", "first_pass_feed_pressure_winter"), rel=1e-3)
    assert cases.state(26)["tds"] == pytest.approx(read("design", "first_pass_permeate_tds"), rel=1e-3)


def test_chain():
    assert trace.problems(trace.rows()) == []
    assert trace.without_requirement(trace.rows(1)) == ["feed tank", "softener", "carbon bed"]
    assert trace.without_requirement(trace.rows(2)) == [] and len(trace.rows(2)) == 17
    assert len(trace.rows()) == 20 and {i for i, _ in trace.broken(trace.rows())} == {"R-08", "R-12"}


def test_impact_of_silica():
    import ch17_impact as impact
    base, new = impact.run(), impact.run({"raw_silica": 32.0})
    assert base["first_pass_recovery"] == pytest.approx(.70) and new["first_pass_recovery"] == pytest.approx(.55)
    assert base["raw_water_design_day"] == pytest.approx(read("design", "raw_water_design_day"), rel=1e-3)


def test_exercises_by_hand():
    import ch17_exercises as ex
    assert ex.p_sat(134) == pytest.approx(304.20, abs=.05)                 # value used in the text
    e, plus, minus, error, _ = ex.sheet(ex.SHEET)
    assert e["Ca"] == pytest.approx(2 * 72 / 40.08, rel=1e-3)
    assert (plus, minus) == (pytest.approx(10.685, abs=.01), pytest.approx(10.403, abs=.01)) and error < 2
    assert ex.silica_limit(30, 8)[1] == pytest.approx(1 - 33 / 83.2, abs=.002)


def test_revised_values_printed_beside_the_first():
    def w(key):
        return read("revised_water", key)

    def s(key):
        return read("revised_steam", key)

    assert w("filter_backwash_flow") == pytest.approx(50 * math.pi * .6 ** 2 / 4, abs=.05)
    assert (w("raw_water_design_day"), w("raw_water_design_day_kabul")) == (pytest.approx(57.69, abs=.01), pytest.approx(64.25, abs=.01))
    assert w("raw_water_design_day_first_winter") == pytest.approx(60.22, abs=.01)
    assert w("raw_water_design_day_first_winter_kabul") == pytest.approx(67.85, abs=.01)
    assert (w("raw_carbon_dioxide"), w("raw_carbon_dioxide_kabul")) == (pytest.approx(10.7, abs=.05), pytest.approx(20.2, abs=.05))
    assert (w("raw_calcite_index"), w("raw_calcite_index_kabul")) == (pytest.approx(.29, abs=.005), pytest.approx(.54, abs=.005))
    assert w("permeate_design_day") == pytest.approx(22.2, abs=.05)
    assert w("first_pass_run_hours_design_day") == pytest.approx(18.5, abs=.05)
    assert w("electric_energy_design_day") == pytest.approx(929, abs=.5)
    assert w("pump_suction_pressure_limit") == .3 and w("high_pressure_pump_stages") == 23 and w("first_winter_recovery") == .65
    assert (s("steam_design_day"), s("steam_peak_instant_machines")) == (pytest.approx(917, abs=.5), pytest.approx(208, abs=.5))
    assert (s("steam_quarter_hour_queue_14"), s("steam_quarter_hour_queue_10")) == (pytest.approx(68, abs=.5), pytest.approx(85, abs=.5))
    loads = int(4 * 900 * .85 / s("sterilizer_occupied_time"))           # whole loads, four machines
    assert loads == 52 and s("start_interval") == 14
    assert basis.years_to_full(loads * 6.8, basis.design_units() / 1.02 ** 10, .02) == pytest.approx(s("years_until_four_are_too_few"), abs=.02)
