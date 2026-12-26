"""Appendix F: the lists agree, and a planted fault is found."""
import copy
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import appF_calc as calc  # noqa: E402
import appF_checks as chk  # noqa: E402
from appF_data import everything, expand, io_rows, load, series  # noqa: E402


@pytest.fixture(scope="module")
def project():
    trips = expand([{**r, "rep": r["unit"], "tag": f"row{i}"} for i, r in enumerate(load("trips"))])
    return everything(), trips, load("central"), io_rows()


def test_the_lists_agree(project):
    assert chk.problems(*project) == []


def test_every_chapter_tag_is_mapped(project):
    known = {r["tag"] for v in project[0].values() for r in v}
    assert len(chk.chapter_tags()) > 100
    assert chk.map_problems(load("tagmap"), known, chk.chapter_tags()) == []
    assert chk.ambiguous(load("tagmap"))["PT-301"] == ["PT-1101", "PT-1301", "PT-3301"]
    assert chk.ambiguous(load("tagmap"))["PT-401"] == ["PT-1401", "PT-3401"]        # chapter 22 rule against train B
    assert len(chk.ambiguous(load("tagmap"))) == 20


@pytest.mark.parametrize("lst, column, value, words", [
    ("instruments", "tag", "PT-3301", "duplicate"), ("lines", "to", "V-9999", "ends at unknown"),
    ("valves", "line", "ST-9999", "on unknown"), ("valves", "fail", "—", "no fail position"),
    ("instruments", "at", "P-9999", "at unknown"), ("equipment", "tag", "P-301", "bad pattern")])
def test_planted_faults_are_found(project, lst, column, value, words):
    lists = copy.deepcopy(project[0])
    lists[lst][0][column] = value
    assert any(words in b for b in chk.problems(lists, *project[1:]))


@pytest.mark.parametrize("tag, words", [("CT-3306", "has no device"), ("PSL-3301", "cause without device"),
                                        ("LSH-4101", "has no device")])
def test_a_lost_instrument_is_found(project, tag, words):
    lists = copy.deepcopy(project[0])
    lists["instruments"] = [r for r in lists["instruments"] if r["tag"] != tag]
    assert any(words in b for b in chk.problems(lists, *project[1:]))


def test_faults_of_the_first_round_are_found(project):
    """Four faults that the first version of the program could not see."""
    lists, trips, central, io = copy.deepcopy(project[0]), *project[1:]
    next(r for r in lists["valves"] if r["tag"] == "PSV-1101")["line"] = "ST-2271"
    next(r for r in lists["lines"] if r["tag"] == "TW-3107")["to"] = "F-3301"
    bad = chk.problems(lists, [r for r in trips if "PSH-3301" not in r["tags"] and "PSH-3302" not in r["tags"]], central, io)
    assert any("PSV-1101" in b and "not on its vessel" in b for b in bad)
    assert "no line feeds F-3401" in bad
    assert "PSH-3302 stops something but stands in no matrix" in bad


def test_every_command_has_a_panel_or_is_declared_open():
    assert set(calc.commands_without_panel()) == chk.OPEN_COMMANDS
    calc.UNITS["gen"], keep = 2, calc.UNITS["gen"]                    # nine commands do not divide by two
    try:
        with pytest.raises(ValueError):
            calc.panels()
    finally:
        calc.UNITS["gen"] = keep


def test_every_tag_in_the_figures_is_listed(project):
    known = {r["tag"] for v in project[0].values() for r in v}
    drawn = chk.drawn_tags()
    assert len(drawn) > 130
    assert {t for _, t in drawn if t not in known} <= {"GA-3300"}


def test_printed_ranges():
    from appF_tables import tag
    assert tag("P-5{1-2}01") == "[P-5101]{.ltr}، [P-5201]{.ltr}"      # was printed as P-5101–01
    assert tag("TT-1{n}0{1-2}") == "[TT-1n01–02]{.ltr}" and tag("V-3{n}01{A-C}") == "[V-3n01A–C]{.ltr}"
    assert tag("ST-22{1-3}1").count("ST-") == 3


def test_series():
    assert series("ZS-1101{A-B}") == ["ZS-1101A", "ZS-1101B"]
    assert series("DS-53{11-34}")[-1] == "DS-5334" and len(series("DS-53{11-34}")) == 24


def test_streams_close():
    for r, limit in calc.residuals(calc.streams()).values():
        assert abs(r) < 0.0015 < limit


def test_salt_of_the_first_pass():
    s, d = calc.streams(), calc.d
    into = s[6] * d("softened_tds") + s[7] * d("second_pass_concentrate_tds")
    gone = s[8] * d("first_pass_concentrate_tds") + s[9] * d("first_pass_permeate_tds_winter")
    assert gone == pytest.approx(into, rel=0.005)


def test_velocities_of_the_owner_chapters():
    u = {r["tag"]: calc.velocity(r)[2] for r in load("lines")}
    assert u["ST-2251"] == pytest.approx(22.8, abs=0.1)              # revised: 208 kg/h in DN25 at 800 kPa
    assert calc.examples()["main 148 kg/h: DN20, DN25 m/s"][0] == pytest.approx(24.85, abs=0.06)     # chapter 25
    assert u["TW-3{n}02"] == pytest.approx(2.30, abs=0.02)           # chapter 37
    assert u["PW-4201"] == pytest.approx(1.18, abs=0.01)             # chapter 30
    assert u["DW-5301"] == pytest.approx(1.12, abs=0.01)             # chapter 31


def test_channels_and_skid():
    c, extra = calc.central()
    assert (c["AI"], c["DI"], c["DO"], c["COM"]) == (17, 18, 17, 5)  # chapter 32
    assert [calc.channels(c[k]) for k in ("AI", "DI", "DO")] == [21, 22, 21]
    assert calc.channels(c["AI"] + extra["AI"]) == 30
    assert calc.channels(10) == 12                                    # no rounding error above a whole number
    m, x, z = calc.centre()
    assert (m, round(x, 3), round(z, 3)) == (340, 1.321, 0.887)       # chapter 37


def test_examples():
    named = calc.examples()
    e = [v for k, v in named.items() if not k.startswith(("main, ", "second pass, first", "  meter", "permeate that"))]
    meters = named["  meter PW-4102, DW-5301, return DW-5302 m3/d"]
    assert meters[0] - meters[2] == pytest.approx(calc.streams()[13], abs=0.01)     # net use = meter minus return
    assert e[0][0] > e[0][1] and e[1][0] > e[1][1]                    # both disagreements are found
    assert e[5] == (22, 23, 24, 17, 30)
    assert e[6][0] == pytest.approx(1.321 + 40 * 2.8 / 340, abs=0.001)
