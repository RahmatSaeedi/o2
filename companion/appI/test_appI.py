import math
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import appI_first as f  # noqa: E402
import appI_tables as t  # noqa: E402


@pytest.fixture(scope="module")
def built():
    pages, lines = t.build()
    return pages, list(t.problems), lines


def test_no_problem_and_all_written(built):
    assert built[1] == []
    assert set(built[0]) == {"equations", "revised", "inputs", "results", "constants", "ledger", "first", "sources",
                             "number", "index.csv"}


def test_silica_by_hand():
    s = 10 ** (4.52 - 731 / 283.15)
    assert f.solubility(10) == pytest.approx(s) and s == pytest.approx(f.D("silica_solubility_winter"), rel=1e-3)
    assert f.y_max(f.c_star(0.7, 10, 1.1), 10, 1.1) == pytest.approx(0.7)
    share = f.W.second_concentrate() / 2.0
    beta, ratio = f.wall_ratio(26, 0.60, True)
    assert ratio == pytest.approx(beta * 26 * (1 - share) / (0.40 * s), rel=2e-3)
    assert f.wall_ratio(22, 0.70, True)[1] == pytest.approx(f.RW("silica_wall_ratio_design"), rel=1e-3)
    assert f.wall_ratio(26, 0.60, True)[1] < 0.9 < 1 < f.wall_ratio(26, 0.65, True)[1]


def test_contact_time():
    assert f.contact(340, 1.2, 0.6) == pytest.approx(f.RW("carbon_contact_time_second_pass_off"), rel=1e-3)
    assert f.contact(363.64, 1.2, 0.55) == pytest.approx(10, rel=1e-3)


def test_samples_are_just_enough():
    u_max = f.largest_u(23.66, 22)
    n = f.samples(1.8, 0.6, u_max)
    assert math.hypot(0.6, 1.8 / math.sqrt(n)) <= u_max < math.hypot(0.6, 1.8 / math.sqrt(n - 1))
    assert f.samples(1.8, 1.1, u_max) is None


def test_ratio_and_direction():
    assert f.ratio(22, 23.66, 34) == pytest.approx(1.66 / 12)
    assert f.ratio(10, 6.6, 6) == pytest.approx(0.85)
    rows = {r[0]: r for r in f.first_rows()}
    for _, _, x0, xs, bad, _ in rows.values():
        assert (xs - x0) * (bad - x0) > 0               # the threshold lies on the unfavourable side
    assert rows["raw_silica"][3] == pytest.approx(22 / f.RW("silica_wall_ratio_first_winter"), rel=1e-3)
    assert f.ratio_at_temperature(10)[1] == pytest.approx(f.RW("silica_wall_ratio_first_winter"), rel=1e-3)
    assert f.ratio_at_temperature(rows["raw_water_temperature_winter"][3])[1] == pytest.approx(1)


def test_measured_silica_against_the_limit():
    limit = f.film_c_star(0.60, True)
    assert f.wall_ratio(limit, 0.60, True)[1] == pytest.approx(1)
    flux, k, beta = f.last_element(0.60)
    assert beta == pytest.approx(math.exp(flux / k)) == pytest.approx(f.wall_ratio(26, 0.60, True)[0])
    assert f.largest_u(limit, 26) == pytest.approx(1.80, abs=0.005)
    assert f.wall_ratio(26, f.recovery_at_saturation(26, False), False)[1] == pytest.approx(1)
    assert f.ratio_with_passage(26, 0.60, rejection=1)[0] == pytest.approx(f.wall_ratio(26, 0.60, True)[1], rel=1e-3)
    assert 0.898 < f.ratio_with_passage(26, 0.60)[0] < 0.92


def test_unknown_scatter_needs_more_samples():
    # by hand: t(4) = 2.132 and t(5) = 2.015
    assert (1.645 * 0.6) ** 2 + (2.015 * 3) ** 2 / 6 <= 2.95 ** 2 < (1.645 * 0.6) ** 2 + (2.132 * 3) ** 2 / 5
    assert f.samples_unknown_scatter(3.0, 0.6, 2.95) == 6 > f.samples(3.0, 0.6, 2.95 / 1.645) == 4


def test_derived_values():
    d = t.derived()
    assert "13.18" in d["steam_per_cycle"] and "1.846" in d["first_pass_feed_flow"] and "0.9818" in d["first_pass_concentrate_flow"]


@pytest.mark.parametrize("v,unit,out", [
    (920.0, "m", r"$920\ \mathrm{m}$"), (0.85, "", "۰٫۸۵"), (193990.0, "USD", r"$193\,990$ دلار"),
    (1.6e-05, "1/K", r"$1.6\times10^{-5}\ \mathrm{1/K}$"), (300.0, "kPa abs", r"$300\ \mathrm{kPa}$ مطلق"),
    (47.157, "m3/d", r"$47.16\ \mathrm{m^3/d}$"), ([1, 1, 1], "housings", "۱:۱:۱"), ([6, 11, 16], "h", "۶، ۱۱ و ۱۶"), ("DN20", "", "[DN20]{.ltr}")])
def test_value(v, unit, out):
    assert t.value(v, unit) == out


def test_fmt():
    assert t.fmt("فولاد 304L با 0.5 و $x_2$ و A-130") == "فولاد [304L]{.ltr} با ۰٫۵ و $x_2$ و [A-130]{.ltr}"
    assert t.fmt("+0.18") == "$+0.18$"
    assert t.fmt("رابطه @eq-app-i-wall با 2") == "رابطه @eq-app-i-wall با ۲"


def test_number_check_sees_a_wrong_number():
    assert t.not_in("برق 193990 و 0.5", "energy 193 990 kWh, 0.50") == []
    assert t.not_in("برق 194990", "energy 193,990 kWh") == [194990.0]
    assert t.not_in("جایگزین A-024 با 5", "Replaces A-024: 5") == []


def test_wrong_label_and_formula_are_reported(monkeypatch):
    real = t.equation_rows()
    bad = {**real, 14: [["ymax", "نام", "شرط", r"1-\frac{c_f}{\beta}"], ["nothing", "نام", "شرط"],
                           ["cf", "نام", "شرط", r"\frac{1}{1-Y}"]]}
    monkeypatch.setattr(t, "equation_rows", lambda: bad)
    t.problems.clear()
    t.equations()
    text = " ".join(t.problems)
    assert "eq-ch14-ymax: the printed formula" in text and "no equation eq-ch14-nothing" in text
    assert "eq-ch14-cf: the printed formula has no left side" in text
    t.problems.clear()


def test_number_index_finds_the_chapter(built):
    page = built[0]["number"]
    assert "[A-117]{.ltr} تا [119]{.ltr} | ۳۶ |" in page and "[U-081]{.ltr} | پیوست [J]{.ltr}" in page
    found = re.findall(r"\[[AU]-(\d{3})\]\{\.ltr\}(?: تا \[(\d{3})\])?", page)
    assert sum(int(b or a) - int(a) + 1 for a, b in found) == sum(e["id"][0] in "AU" for e in t.ledger())


def test_superseded_rows_are_marked(built):
    ledger = built[0]["ledger"]
    for key in ("A-119", "U-036", "D-003", "A-165", "U-069", "A-152", "D-004", "U-074"):
        row = next(line for line in ledger.splitlines() if f"| [{key}]{{.ltr}} |" in line)
        assert "**" in row
    assert len(re.findall(r"^\| (?:[۰-۹]+|پیوست \S+) \| \[[ADU]-", ledger, re.M)) == len(t.ledger())


def test_table_rerun_with_silica_26():
    """Table 'rerun': the revised program takes 0.05 and 0.10 from the recovery of the first design (made in memory)."""
    sys.path.insert(0, os.path.join(t.ROOT, "companion", "appC"))
    from appC_change import published
    first = published({"raw_silica": 26.0})["first_pass_recovery"]
    assert round(first - f.W.START_LOWER, 2) == 0.60 and round(first - 0.10, 2) == 0.55
    assert f.wall_ratio(26, 0.60, True)[1] == pytest.approx(0.898, abs=5e-4)
    assert f.RW("carbon_contact_time_second_pass_off") == pytest.approx(340 / 2000 * 60)
