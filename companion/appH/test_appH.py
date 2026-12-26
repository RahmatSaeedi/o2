import datetime
import math
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import appH_ageing as a  # noqa: E402
import appH_register as r  # noqa: E402

DATA = r.load()


def test_every_row_is_complete_and_unique():
    rows = DATA["standards"]
    for row in rows:
        assert row["g"] in DATA["groups"] and row["by"] in r.BY and row["key"] and row["s"]
        assert row["by"] != "IHS" or row.get("nc")      # a trade catalogue proves no current status
        assert row.get("have") or row["url"].startswith("https://")
        assert bool(row["date"]) != bool(row.get("nodate"))
        assert re.fullmatch(r"(\d{4}(-\d\d){0,2})?", row["date"])
        re.compile(row["rx"])
    for field in ("d", "key"):
        assert len({row[field] for row in rows}) == len(rows)


def test_edition_year_agrees_with_date():
    """The year in the name may be older than the national date, never newer."""
    for row in DATA["standards"]:
        year = re.search(r":(\d{4})", row["d"])
        if year and row["date"]:
            assert int(year.group(1)) <= int(row["date"][:4])


def test_scan():
    texts = {3: "x EN 285 y", 4: "EN 2850x [@bsi285x]", 5: "[@bsi285; @z]", 6: "B31.10 B31.1"}
    assert r.used_in(texts, r"EN 285(?!\d)", ["bsi285"]) == [3, 5]
    assert r.used_in(texts, r"B31\.1(?!\d)") == [6]
    assert r.used_in({12: "x", "E": "x", 3: "x"}, "x") == [3, 12, "E"]
    assert r.fa([4, "E"]) == "۴، پیوست [E]{.ltr}"
    assert r.fa([4, 17]) == "۴، ۱۷" and r.fa([]) == "هیچ"


def test_scan_reads_all_chapters():
    assert sorted(r.chapters()) == list(range(1, 46))
    assert "".join(sorted(r.appendices())) == "ABCDEFG"


def test_window_edges():
    end = datetime.date(2026, 12, 25)
    assert a.inside("2022-01-27", end) and a.inside("2026", end) and a.inside("2021-12-25", end)
    assert not a.inside("2021-11-30", end) and not a.inside("2021-12-24", end)
    for row in DATA["standards"]:              # nothing lies in the doubtful month or year
        assert row["date"] not in ("2021", "2021-12")


def test_groups_add_up_to_the_whole():
    rows, groups = a.count(DATA), a.by_group(DATA)
    assert sum(n for n, _ in groups.values()) == len(rows)
    assert sum(k for _, k in groups.values()) == sum(c for _, c in rows)


def test_ageing_formulas():
    assert a.rate(20, 40) == pytest.approx(.1)
    assert a.chance(8, .1, a.interval(8, .1, .3)) == pytest.approx(.3)
    assert a.chance(1, .1, 1e-6) == pytest.approx(1e-7, rel=1e-4)      # small E: P = E
    assert a.chance(8, .12, 1.5) == pytest.approx(1 - math.exp(-.12 * 1.5) ** 8)


def test_against_random_draws():
    assert a.simulate(8, .12, .5, runs=8000) == pytest.approx(a.chance(8, .12, .5), abs=.02)
