"""Tests of appendix E: hand values, a second route and the published values of chapters 35 and 36."""
import math
import os
import sys
from datetime import date

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import appE_documents as E  # noqa: E402
from bookdata import read  # noqa: E402


def test_register_holds_every_number_once():
    numbers = [n for s in E.register() for n in s.numbers]
    assert sorted(numbers) == list(range(1, 28))


def test_lengths_against_the_drawing():
    by = {n: s for s in E.register() for n in s.numbers}
    assert by[2].length == pytest.approx(math.pi * 958, abs=1)       # mean diameter of the shell
    assert (by[24].length, by[25].length) == (pytest.approx(2430, abs=1), pytest.approx(2807, abs=1))   # appendix D
    total = sum(by[n].length for n in range(1, 8))
    assert total == pytest.approx(16217, abs=2)                      # chapter 36


def test_thickness_table_by_hand():
    assert E.thickness_range(8) == (pytest.approx(3.175), 16)        # 1/8 in to 2 T
    assert E.thickness_range(3) == (3, 6)                            # thinner than 1/8 in: from T
    with pytest.raises(ValueError):
        E.thickness_range(20)


def test_coverage_of_the_three_coupons():
    assert E.covered([(E.OPEN, 8)]) == list(range(1, 28))
    assert E.covered([(E.BOTH, 8)]) == [1, 2, 3] + list(range(14, 28))
    assert set(range(1, 28)) - set(E.covered([(E.BOTH, 8), (E.BACKED, 4)])) == set(range(8, 14))
    assert E.covered([(E.BOTH, 8)], strict=False) == list(range(1, 8)) + list(range(14, 28))
    assert E.seams(E.covered([(E.BOTH, 8)])) == 19 and E.seams(range(1, 28)) == 29
    assert E.covered([(E.OPEN, 3)]) == [4, 5, 6, 7] + list(range(14, 28))


def test_limits_agree_with_chapter_36():
    assert E.arc_energy(12, 150, 90) == pytest.approx(read("ch36", "weld_arc_energy"), rel=1e-3)
    assert 60 * 1800 / (E.Q_MAX * 1000) == pytest.approx(read("ch36", "weld_travel_speed_slowest"))
    # the window of power must hold at both ends of the speed range at once
    least, most = E.power_window(95)[0], E.power_window(75)[1]
    assert least < 1800 < most
    for u in (75, 80, 90, 95):
        for w in (least, most):
            assert E.Q_WEAK - 1e-9 <= 60 * w / u / 1000 <= E.Q_MAX + 1e-9


def test_check_pass_finds_each_fault_alone():
    good = {"kind": "fill", "volts": 12, "amps": 150, "seconds": 800, "wire": 2692, "before": 90, "o2": None}
    assert E.check_pass(good, 1200)[3] == []
    assert "speed" in E.check_pass(good | {"seconds": 700}, 1200)[3][0]
    hot = E.check_pass(good | {"amps": 180, "seconds": 940}, 1200)[3]    # power and speed inside imply energy inside,
    assert "power 2160" in hot[0] and "over 1.5" in hot[1]               # so too much energy always comes with too much power
    low = E.check_pass(good | {"volts": 11.9}, 1200)[3]
    assert len(low) == 1 and "power 1785" in low[0]
    assert "start" in E.check_pass(good | {"before": 151}, 1200)[3][0]
    root = good | {"kind": "root", "volts": 11, "amps": 110, "seconds": 960, "wire": 1989, "o2": 60}
    assert E.check_pass(root, 1200)[3] == []
    assert "oxygen" in E.check_pass(root | {"o2": 180}, 1200)[3][0]
    assert "filler" in E.check_pass(root | {"wire": 2300}, 1200)[3][0]


@pytest.mark.parametrize("length", [100, 150, 151, 1200, 1205, 3009.6])
@pytest.mark.parametrize("overlap", [0, 10, 20])
def test_films_by_laying_them_down(length, overlap):
    n, end = 1, 150
    while end < length - 1e-9:                                       # second route: one film at a time
        n, end = n + 1, end + 150 - overlap
    assert E.films_line(length, 150, overlap) == n
    ring = E.films_ring(length, 150, overlap)
    assert ring * (150 - overlap) >= length > (ring - 1) * (150 - overlap)


def test_record_has_one_fault_only():
    import appE_results as R
    bad = [E.check_pass(dict(zip(R.KEYS, row)), 1200)[3] for row in R.W1]
    assert [k for k, b in enumerate(bad, 1) if b] == [4]


def test_model_too_good_against_chapter_36():
    # chapter 36: divided by 1.6, the model melts 15.0 mm2 at 75 mm/min (1.44 kJ/mm) and 12.8 at 90 (1.20)
    q = E.energy_if_model_too_good()
    assert 1.20 < q < 1.44
    assert (12.75 + (q - 1.2) / 0.24 * (15.0 - 12.75)) == pytest.approx(14.5, abs=0.01)


def test_calendar_quarters():
    used = [date(2026, 1, 20), date(2026, 3, 14), date(2026, 4, 2), date(2026, 8, 9)]
    assert not E.quarter_missed(used, date(2026, 9, 1))
    assert E.quarter_missed(used[:2] + used[3:], date(2026, 9, 1))       # nothing from April to June
    assert not E.quarter_missed([date(2026, 1, 1), date(2026, 6, 30)], date(2026, 7, 1))   # almost six months apart
    assert E.lapsed([date(2026, 1, 1), date(2026, 6, 30)], 3, date(2026, 7, 1)) == date(2026, 4, 1)


def test_coupon_and_dates():
    assert E.coupon_length(E.CUTS) == 50 + 60 + 120 + 30 + 27
    assert E.add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert E.add_months(date(2026, 12, 15), 12) == date(2027, 12, 15)
    used = [date(2026, 4, 2), date(2026, 8, 9)]
    assert E.lapsed(used, 3, date(2026, 9, 1)) == date(2026, 7, 2)
    assert E.lapsed(used, 6, date(2026, 9, 1)) is None
