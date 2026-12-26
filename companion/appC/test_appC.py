"""Tests of the appendix C programs. Slow rebuild of the whole book: appC_rebuild.py, by hand."""
import os

import pytest

import appC_catalogue as C
import appC_rebuild as R
import appC_sheet as S
from bookdata import read


def test_pencil_case():
    assert S.blowdown(1000, 20, 520) == pytest.approx(40)


def test_two_roads_and_project():
    b = S.blowdown(**S.INPUT)
    assert b == pytest.approx(read("design", "blowdown_design_day"), rel=1e-3)
    assert S.follow(S.INPUT["steam"], b, S.INPUT["feed_salt"], S.WATER, 300) == pytest.approx(500, rel=1e-3)


def test_step_length_does_not_matter():
    b = S.blowdown(**S.INPUT)
    a = [S.follow(S.INPUT["steam"], b, S.INPUT["feed_salt"], S.WATER, 8, dt=h) for h in (0.02, 0.01)]
    assert a[0] == pytest.approx(a[1], rel=2e-3)


def test_refuses_what_has_no_meaning():
    with pytest.raises(ValueError):
        S.blowdown(1000, 500, 500)


def test_each_planted_fault():
    seen = {n: [k for k, ok in S.tests(*f).items() if not ok] for n, f in S.FAULTS.items()}
    assert seen["no fault"] == []
    assert "second" not in seen["blowdown feed forgotten, both"]
    assert "pencil" in seen["blowdown feed forgotten, both"]
    assert seen["steam in kg/h"] == ["project"]
    assert seen["droplets not in the model"] == []


def test_sheet_equals_program():
    c = S.sheet()
    assert c["C6"] == pytest.approx(S.blowdown(**S.INPUT), rel=1e-9)
    assert c["C9"] == c["C10"] == 1
    assert [c["C2"], c["C3"], c["C4"]] == [S.INPUT[k] for k in ("steam", "feed_salt", "limit")]


def test_catalogue_against_a_plain_count():
    n = 0
    for name in os.listdir(C.COMPANION):
        path = os.path.join(C.COMPANION, name)
        files = os.listdir(path) if os.path.isdir(path) and C.SCOPE.match(name) else [name]
        n += sum(f.endswith(".py") and f != "__init__.py" for f in files)
    assert n == len(C.programs())


def test_compare_sees_a_changed_number():
    assert R.compare("a 1.2345 b", "a  1.2345 b") == "spaces"
    assert R.compare("a 1.2345 b", "a 1.2346 b") == "digits"
    assert R.compare("a 1.2345 b", "a 1.3345 b") == "other"
    assert R.compare("a 1 b", "a 1 c") == "other"


def test_guide_names_every_program_once():
    """Every program stands in the tables by chapter, except those that only print examples or results."""
    import re
    path = os.path.join(C.ROOT, "appendices", "C", "_C-g-catalogue.qmd")
    with open(path, encoding="utf-8") as fh:
        text = fh.read().split("{#sec-app-c-catalogue}")[1]
    listed = [n for line in text.splitlines() if line.startswith("|") for n in re.findall(r"`(\w+\.py)`", line.split("|")[1])]
    helper = re.compile(r"_(answers|examples|exercises|results|revised|studio|plots|figures)\.py$|^(ch42_base|bookdata|conftest)\.py$")
    want = {p.name for p in C.programs() if not p.test and not helper.search(p.name)}
    assert set(listed) == want and len(listed) == len(want)


def test_reach_of_one_input():
    """The published numbers come back unchanged; one input moves many values and more chapters than read it."""
    import json
    import appC_change as G
    with open(os.path.join(C.COMPANION, "design", "expected", "handover.json"), encoding="utf-8") as fh:
        book = {k: r["value"] for k, r in json.load(fh).items()}
    assert G.published() == book
    hit = G.moved({"units_per_case": 3.0})
    assert {"units_design_day", "sterilizers_duty", "generator_capacity"} <= hit
    assert not {"atmospheric_pressure", "dialysis_stations"} & hit
    assert set(G.users("units_per_case")) < set(G.must_run(hit))
    assert "ch15" in G.makers()                  # it uses the input without read()


def test_revised_design_by_hand():
    """60 x 15 x 0.85 / occupied time; five machines with 54 and with 63 loads."""
    n = 60 * 15 * 0.85 / read("revised_steam", "sterilizer_occupied_time")
    assert [-(-54 // n), -(-63 // n)] == [5, 5] == [read("revised_steam", "sterilizers_working_design_day")] * 2


def test_droplets_that_come_back():
    x = 1 - read("design", "condensate_return_fraction")
    b = S.blowdown(**S.INPUT)
    makeup = (b + x * S.INPUT["steam"]) * read("design", "first_pass_permeate_tds")      # salt in, from the make-up water
    assert S.with_droplets_returned() == pytest.approx(makeup / (b + x * 0.01 * S.INPUT["steam"]), rel=1e-3)
    assert S.winter() == pytest.approx(500 * read("design", "first_pass_permeate_tds_winter") / read("design", "first_pass_permeate_tds"), rel=1e-3)
