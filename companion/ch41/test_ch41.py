"""Tests of chapter 41: hand values, second routes and published numbers."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ch41_count as C  # noqa: E402
import ch41_evidence as E  # noqa: E402
import ch41_probes as P  # noqa: E402
import ch41_trace as M  # noqa: E402


def test_bound_by_hand():
    assert C.bound_no_failure(3) == pytest.approx(1 - 0.05 ** (1 / 3))
    assert (1 - C.bound_no_failure(3)) ** 3 == pytest.approx(0.05)
    assert C.bound(0, 59) == pytest.approx(C.bound_no_failure(59), abs=1e-9)
    assert C.runs_needed(0.05) == 59 and 0.95 ** 59 < 0.05 < 0.95 ** 58


def test_repeating_against_simulation():
    assert C.simulate_repeating(0.5, 4, trials=40_000) == pytest.approx(C.passes_by_repeating(0.5, 4), abs=0.01)


def test_one_failure():
    assert C.at_most(1, 93, 0.05) <= 0.05 < C.at_most(1, 92, 0.05)


def test_tolerance_factor_published():
    # NIST/SEMATECH handbook 7.2.6.3: 1.8740 (N = 43) and 4.4111 (N = 6), 90 % share, 99 % confidence
    assert P.tolerance_factor(43, 0.9, 0.99) == pytest.approx(1.8740, abs=2e-4)
    assert P.tolerance_factor(6, 0.9, 0.99) == pytest.approx(4.4111, abs=2e-4)


def test_tolerance_factor_by_drawing():
    assert P.factor_by_drawing(6, trials=40_000) == pytest.approx(P.tolerance_factor(6), rel=0.02)


def test_story():
    acc = P.T_LOW + P.guard_band(P.combined())
    assert all(min(r) > acc for r in P.READINGS.values())                       # every raw reading passes
    assert [k for k, (a, b) in P.CORRECTION.items() if abs(b - a) > P.DRIFT_LIMIT] == [7]
    after = [P.corrected(v, P.CORRECTION[7][1]) for v in P.READINGS[7]]
    assert min(after) < P.T_LOW and max(after) < acc
    assert P.lower_limit(P.SECOND) > acc
    assert P.SECOND_HIGH < P.T_HIGH - P.guard_band(P.combined()) and P.SECOND_HIGH - min(P.SECOND) < 2
    before = [P.corrected(v, P.CORRECTION[7][0]) for v in P.READINGS[7]]
    assert P.runs_for(P.mean(before) - acc, P.stdev(before)) == 7
    assert P.mean(after) < acc                                       # then no number of runs is enough
    assert len(P.SECOND) == 10 and P.SECOND_EQUILIBRATION <= 15
    assert P.SECOND_REFERENCE == E.REFERENCE
    assert E.REFERENCE - 3 * .06 > round(P.SECOND_REFERENCE - P.mean(P.SECOND), 2) + acc


def test_chance_to_pass():
    assert P.pass_chance(10, 3.654) == pytest.approx(P.pass_by_drawing(10, 3.654), abs=0.01)
    assert P.pass_chance(3, 0) == pytest.approx(0, abs=0.01) and P.pass_chance(10, 1.6449) == pytest.approx(0.05, abs=1e-3)


def test_indicator():
    t = E.time_for(0.5)
    assert E.negative_indicator(t) == pytest.approx(0.5)
    assert t * 60 == pytest.approx(28.4, abs=0.1)


def test_air_gap_and_chart():
    y = E.air_for_gap(135.3, 2)
    assert E.t_sat((1 - y) * E.p_sat(135.3)) == pytest.approx(133.3, abs=1e-3)
    assert E.mean_run_length(1.5, trials=5000) == pytest.approx(1 / E.signal(1.5), rel=0.06)
    assert 1 / E.signal(0) == pytest.approx(370.4, abs=0.1)


def test_equilibration_by_steps():
    gap, t = 30.0, 0.0
    while gap > 1.5:
        gap -= gap / 10 * 0.001
        t += 0.001
    assert t == pytest.approx(E.equilibration(10, 30, 1.5), abs=0.01)


def test_matrix():
    assert M.gaps(M.COVERS) == ["R11"] and M.orphans(M.COVERS) == ["T11"]
    assert M.to_repeat(["R5", "R6"], M.COVERS) == ["T4", "T6", "T10"]
    assert M.to_repeat(["R4", "R9"], M.COVERS) == ["T5", "T8", "T10"]
    assert math.isclose(sum(map(sum, M.matrix(M.COVERS).values())), sum(map(len, M.COVERS.values())))
