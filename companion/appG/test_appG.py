"""Tests of appendix G.   python -m pytest companion/appG -q"""
import csv
import math
import os
import random
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import appG_forms as f  # noqa: E402
import appG_limits as lim  # noqa: E402
import appG_records as rec  # noqa: E402
from bookdata import constant, read  # noqa: E402

FORMS = f.load()
BY = {x["code"]: x for x in FORMS}


def sample(code, start):
    return next(r[2] for r in BY[code]["rows"] if r[0].startswith(start))


def fa(x, digits=None):
    s = str(x) if digits is None else f"{x:.{digits}f}"
    return s.translate(f.FA).replace(".", "٫")


def test_files_on_disk_are_in_step():
    for path, text in f.files(FORMS).items():
        assert open(path, encoding="utf-8", newline="").read() == text, path


def test_every_form_has_a_place_and_an_empty_column():
    assert len(BY) == len(FORMS) == 33
    for x in FORMS:
        rows = list(csv.reader(open(os.path.join(f.HERE, "forms", x["code"] + ".csv"), encoding="utf-8-sig")))
        assert len(rows) == len(x["rows"]) + 1
        assert all(r[-1] == "" and len(r) == len(rows[0]) for r in rows[1:])
        assert not re.search(r"[$\\{}]|\*\*|@", "".join(map("".join, rows))), x["code"]


def test_a_wrong_line_is_refused(tmp_path):
    p = tmp_path / "x.txt"
    p.write_text("== A | card | g | t\none ;; two\n", encoding="utf-8")
    with pytest.raises(ValueError):
        f.load(p)


def test_samples_use_the_project_values():
    interval = fa(round(read("revised_steam", "start_interval")))      # the samples show revision 1 of both sheets
    assert interval in sample("REQ", "شرط") and interval in sample("IF", "شرط")
    assert fa(read("design", "start_interval")) in BY["REQ"]["after"]
    assert fa(round(lim.before_valve(765, 207, 143))) in sample("IF", "بازه عرضه")
    assert str(round(read("design", "steam_peak_minute"))) in sample("REQ", "مقدار")
    assert fa(read("design", "supply_dryness")) in sample("IF", "کیفیت")
    assert fa(lim.acceptance(134, .147, 1.645, 1), 2) in sample("RUN", "حد پذیرش")
    assert str(constant("leak_test_limit_10min")) in "".join(BY["DAY"]["rows"][2])


def test_links_by_a_second_route():
    """Affected = every form from which a chain of `needs` leads back to the start."""
    rows = rec.load()

    def reaches(i):
        return i == "DEC-01" or any(reaches(n) for n in rows[i]["needs"])
    assert set(rec.affected(rows, "DEC-01")) == {i for i in rows if reaches(i)}
    parts = rec.split(rows, "DEC-01", "10", "14")
    assert [len(v) for v in parts.values()] == [4, 7, 3, 1]


def test_links_survive_a_circle():
    rows = rec.load()
    rows["DEC-01"]["needs"] = ["CX-01"]
    assert len(rec.affected(rows, "DEC-01")) == 14


def test_repaired_records_have_no_interval_gap():
    rows = rec.load()
    for i in ("DEC-01", "CAL-23", "REQ-05", "IF-05"):
        rows[i]["value"] = "14"
    rows["TR-11"]["evidence"] = "CX-02"      # the only test in which the controller sets the interval
    left = rec.gaps(rows)
    assert len(left) == 3 and not any("says" in g or "evidence" in g for g in left)


def test_acceptance_limit_against_random_readings():
    """True value exactly on the limit: only 5 percent of readings pass a limit moved by 1.645 u."""
    rng, u = random.Random(4), .05
    limit = lim.acceptance(1.3, math.sqrt(2) * u, 1.645, -1)
    n = 40000
    passed = sum((1.3 + rng.gauss(0, u)) - rng.gauss(0, u) <= limit for _ in range(n)) / n
    assert passed == pytest.approx(.05, abs=.005)


def test_pressure_before_the_valve():
    """Chapter 40 prints 537 and 626; with 10 min the promise of interface sheet 5 (628) and its alarm (560) fail."""
    ten, fourteen = lim.before_valve(694, 207, 143), lim.before_valve(765, 207, 143)
    assert (round(ten), round(fourteen)) == (537, 626)
    assert ten < 560 < fourteen < lim.before_valve(724, 152, 143)


def test_bypass_and_dates():
    q = .01
    assert lim.bypass(q / (1 - q) * lim.HOURS, q) == pytest.approx(2)
    assert lim.bypass(lim.HOURS, q) == pytest.approx(1 / q)
    assert lim.last_sample_day(120, (5, 15, 3, 7), 70) == 70
