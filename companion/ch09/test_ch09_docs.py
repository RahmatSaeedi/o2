import copy
import math
import random

import pytest

from ch09 import ch09_docs as D
from ch09 import ch09_docset as S


def test_balance_by_hand():
    assert D.residual(D.STREAMS, ["S3", "S5"], ["S4", "S6"]) == 42 + 300 - 12 - 342 == -12


def test_isometric_from_a_view_along_the_diagonal():
    """Second route: project on a plane at right angles to (1, 1, -1) with vector algebra."""
    n = [1 / math.sqrt(3), 1 / math.sqrt(3), -1 / math.sqrt(3)]

    def seen(p):
        along = sum(a * b for a, b in zip(p, n))
        return [a - along * b for a, b in zip(p, n)]
    for p in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        assert math.isclose(math.hypot(*seen(p)), math.sqrt(2 / 3))
        assert math.isclose(math.hypot(*D.iso(*p)), 1)
    p, q = (2000, 1500, 0), (300, -40, 700)
    ratio = math.dist(seen(p), seen(q)) / math.dist(D.iso(*p), D.iso(*q))
    assert math.isclose(ratio, math.sqrt(2 / 3))
    assert math.dist(D.iso(5, 7, 9), D.iso(5 + 40, 7 + 40, 9 - 40)) < 1e-9


def test_rotation_keeps_lengths_and_turns_east_to_north():
    x, y, z = D.to_room((1, 0, 0), (10, 20, 30), 90)
    assert (round(x, 9), round(y, 9), z) == (10, 21, 30)
    assert D.to_room((-160, 600, 1750), D.CORNER, 0) == (2840, 1500, 1800)


def test_cut_lengths_by_hand():
    assert D.cut_length(900, D.CHAIN_A) == 900 - 57 - 2 - 2 - 62 - 3 == 774
    assert D.cut_length(840, D.CHAIN_B) == 840 - 356 - 127 == 357


def test_tolerance_against_random_assemblies():
    """Uniform independent errors: never beyond the worst case; spread = rss / sqrt 3."""
    worst, rss = D.worst_and_rss(D.LIMITS)
    rng = random.Random(9)
    sums = [sum(rng.uniform(-t, t) for _, n, t in D.LIMITS for _ in range(n)) for _ in range(20000)]
    assert max(map(abs, sums)) <= worst
    sd = math.sqrt(sum(s * s for s in sums) / len(sums))
    assert abs(sd / (rss / math.sqrt(3)) - 1) < 0.03
    beyond = sum(abs(s) > rss for s in sums) / len(sums)
    assert 0.07 < beyond < 0.09


def test_velocity_by_hand_and_stale_by_counting():
    assert math.isclose(D.velocity(120, 400, 40.9), 0.033333 * 0.46238 / 1.3138e-3, rel_tol=1e-3)
    rng = random.Random(3)
    hits = sum(any(rng.random() < 0.1 for _ in range(6)) for _ in range(40000)) / 40000
    assert abs(hits - D.stale(6, 0.1)) < 0.01
    assert D.pairs(6) == sum(1 for i in range(6) for j in range(i))


def test_loop():
    assert math.isclose(D.cable(60, 0.5), 4.2)
    assert D.loop_max(24, 12, 0.021) == pytest.approx(571.43, abs=0.01)


def test_the_check_finds_every_planted_fault_and_nothing_in_issue_b():
    kinds = sorted(k for k, _ in S.check(S.load("A")))
    assert kinds == ["access", "balance", "drain", "interface"] + 7 * ["issue"] + ["place", "size", "tag"]
    assert S.check(S.load("B")) == []


def test_a_new_fault_in_issue_b_is_found():
    d = copy.deepcopy(S.load("B"))
    d["nozzles"]["N2"]["dn"] = 25
    assert [k for k, _ in S.check(d)] == ["size"]


def test_numbers_of_the_drawing_and_of_the_calculation_agree():
    path = S.load("B")["lines"][0]["path"]
    assert path[-1][0] - path[-2][0] == 840
    assert S.load("A")["lines"][0]["path"][-1][0] - 2000 == 900


def test_a_person_finds_what_the_first_program_did_not_ask():
    d = S.load("B")
    assert S.untapped(d) == []
    d["tappings"] = {}
    assert S.check(d) == [] and len(S.untapped(d)) == 3
    assert 240 < D.cut_length(840, D.CHAIN_B) - 42.5      # every tapping stays on the shortest possible pipe


def test_45_degree_offset_and_pressure_drop_by_hand():
    assert 300 / math.sin(math.pi / 4) - 2 * 29 - 4 == pytest.approx(362.26, abs=0.01)
    assert D.drop(120, 400, 26.7, 6.5, 0.025) == pytest.approx(0.025 * 6.5 / 0.0267 * 27.5**2 / 2 / 0.4624 / 1000, rel=5e-3)
