"""Tests of appendix D: each relation against a second route, each sheet number against chapter 35."""
import csv
import glob
import math
import os

import appD_data as D
import numpy as np
import pytest
from appD_data import C
from bookdata import read

ROOT = os.path.dirname(os.path.dirname(D.HERE))


def test_flat_marks_are_the_printed_ones():
    for tag, printed in (("N1", 2006), ("N2", 502), ("N6", 1254)):
        assert D.arc(D.NOZZLES[tag][2], D.SEAM_W1, D.SURFACE["flat"]) == pytest.approx(printed, abs=0.5)


def test_tape_on_the_outside_by_adding_chords():
    n, r, span = 20000, D.SURFACE["outer"] / 2, math.radians(240)
    chords = n * 2 * r * math.sin(span / n / 2)
    assert D.arc(0, D.SEAM_W1, 2 * r) == pytest.approx(chords, rel=1e-6)


def test_mark_and_angle_are_inverse():
    for tag, v in D.NOZZLES.items():
        d = D.JACKET["outer"]
        assert D.angle_if_marked(D.arc(v[2], D.SEAM_W4, d), D.SEAM_W4, d) == pytest.approx(v[2] % 360, abs=1e-9)


def brute_slot(r_tip, theta, w, direction=None):
    """Move the half shell in small steps; note where it cuts the rectangle of the neck."""
    r, b, far = C.DJ / 2, math.radians(D.beta(theta, direction)), 0.0
    n = (math.cos(b), math.sin(b))
    side = (-math.sin(b), math.cos(b))
    a = np.linspace(0, math.pi / 2, 90001)
    for shift in np.arange(0, 600, 0.5):          # the half stands this far outside its final place
        x, y = shift + r * np.cos(a), r * np.sin(a)
        along, across = x * n[0] + y * n[1], x * side[0] + y * side[1]
        hit = a[(along <= r_tip) & (np.abs(across) <= w)]
        far = max(far, hit.max()) if hit.size else far
    return r * (far - b - math.asin(w / r))


def test_slot_against_a_moving_shell():
    for r_tip, theta, w in ((545, 270, 20.3), (560, 180, 40.0)):
        assert D.slot_extra(r_tip, theta, w) == pytest.approx(brute_slot(r_tip, theta, w), abs=0.3)
    for r_tip in (545, 640):                                           # turned direction: even the full neck passes
        assert D.slot_extra(r_tip, 0, 20.3, direction=315) == pytest.approx(brute_slot(r_tip, 0, 20.3, 315), abs=0.3)
    assert D.slot_extra(640, 270, 20.3) is None
    assert 640 * math.sin(math.radians(60)) > C.DJ / 2 + C.TJ          # even the middle of the neck


def test_no_slot_when_the_neck_points_along_the_motion(monkeypatch):
    monkeypatch.setattr(D, "beta", lambda th, d=None: 0.0)
    assert D.slot_extra(640, 0, 20.0) == pytest.approx(0, abs=1e-9)


def test_chain_of_radii_of_the_bars():
    travel, locked, unlocked, touch = D.bar_travel()
    assert (travel, locked, unlocked, D.bar_travel_least()) == (33, 158, 125, 28)
    assert unlocked < D.HUB_R and unlocked > touch          # the finding, and why it can still work
    # corners of two neighbours at the touching radius fall together
    x, y = touch, C.BAR_W / 2
    a = math.radians(30)
    assert (x * math.cos(a) + y * math.sin(a), x * math.sin(a) - y * math.cos(a)) == pytest.approx((x, y))


def test_which_necks_are_reinforced():
    short = {t for t in D.NOZZLES if sum(D.reinforcement(t)[1:]) < D.reinforcement(t)[0]}
    assert short == {"N1", "N3", "N4", "N5", "N6"}
    need, wall, neck = D.reinforcement("N1", neck=8.0)
    assert wall + neck > need
    # the least neck of the vessel rulings closes the balance exactly
    need, wall, neck = D.reinforcement("N1", neck=read("revised_vessel", "nozzle_dn25_neck_required"))
    assert wall + neck == pytest.approx(need, rel=2e-3)
    for tag in ("N1", "N2"):                                 # round holes of the same necks in the jacket
        need, wall, neck = D.reinforcement(tag, wall="jacket")
        assert wall + neck > need


def test_guide_ring_welds_by_adding_the_pieces():
    for r, length in zip((465, 525), D.guide_weld_lengths()):
        piece = math.radians(30) * r - 2 * r * math.asin(41 / 2 / r)
        assert length == pytest.approx(12 * piece, abs=0.5)
    assert D.bridge_with_ring(525) == pytest.approx(129, abs=1)          # chapter 35
    assert D.bridge_with_ring(520) > D.bridge_with_ring(525)


def test_a_fillet_on_the_rim_uses_up_the_clearance():
    assert C.R_DOOR + 5 == C.R_RING - C.COLLAR_B


def test_register_runs_in_both_directions_and_is_the_printed_one():
    import re
    for a, others in D.RELATED.items():
        assert all(a in D.RELATED[b] for b in others), a
    text = open(os.path.join(ROOT, "appendices", "D", "_D-a-conventions.qmd"), encoding="utf-8").read()
    rows = dict(re.findall(r"\| \[CH-950-(\S+?)\]\{\.ltr\} \|[^|]*\| \[([^\]]*)\]\{\.ltr\} \|", text))
    assert {k: v.split(", ") for k, v in rows.items()} == {k: D.related(k) for k in D.RELATED}


def test_nothing_crosses_a_seam():
    assert min(g for _, g in D.spacings()) > 0


def test_jacket_collapse_uses_the_formula_that_gives_chapter_34(monkeypatch):
    k = 7 / 966
    p = 2.42 * C.EM * k ** 2.5 / ((1 - .09) ** .75 * (1350 / 966 - .45 * math.sqrt(k)))
    assert p / 3 == pytest.approx(C.d_("chamber_allowed_external_pressure"), rel=1e-3)
    assert D.jacket_collapse() / 3 < C.d_("atmospheric_pressure") / 1000 < D.jacket_collapse()


def test_door_change_keeps_the_nominal_gap():
    v = D.thicker_door(32.0)
    assert v["L1"] - 32 - C.BAR_H == C.L1 - C.TD - C.BAR_H
    assert v["left to machine from plate 35"] == pytest.approx(35 - 0.3 - 32)


def test_schedule_is_the_one_of_chapter_35():
    import re
    text = open(glob.glob(os.path.join(ROOT, "chapters", "35", "_35-b*"))[0], encoding="utf-8").read()
    to_latin = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
    rows = {m[0]: m for m in re.findall(r"\| \[(N\d+)\]\{\.ltr\} \|[^|]*\| \[DN(\d+)\]\{\.ltr\} \| (\d+) \| (\d+) \|", text.translate(to_latin))}
    assert len(rows) == 10
    for tag, (_, dn, ang, z) in rows.items():
        assert D.NOZZLES[tag][1:4] == (int(dn), int(ang), int(z))


def test_sheets_on_disk_are_the_ones_the_program_draws(tmp_path, monkeypatch):
    import appD_sheets as S
    here = S.DIAG
    monkeypatch.setattr(S, "DIAG", str(tmp_path))
    S.main()
    for f in os.listdir(tmp_path):
        assert open(os.path.join(here, f), encoding="utf-8").read() == open(tmp_path / f, encoding="utf-8").read(), f
