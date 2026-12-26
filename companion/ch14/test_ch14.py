import math

import pytest

from ch14 import ch14_ageing as G, ch14_balance as B, ch14_film as F, ch14_projection as P, ch14_scaling as S


def test_balance_against_drop_by_drop():
    for Y, R in ((.75, .98), (.5, .9), (.85, .995)):
        cc, cp = B.march(Y, R)
        assert math.isclose(cc, B.cf_path(Y, R), rel_tol=1e-4)
        assert math.isclose(cp, B.cp_path(Y, R), rel_tol=1e-4)
        assert math.isclose(B.cf_box(Y, 1 - B.cp_path(Y, R)), B.cf_path(Y, R), rel_tol=1e-9)


def test_hand_values():
    assert B.cf_box(.75, 1) == 4 and B.cf_path(.75, 1) == 4
    assert math.isclose(B.element_recovery(.75, 2), .5)


def test_film_two_routes():
    for x, R in ((.1, .99), (.5, .9), (1, 1)):
        assert math.isclose(F.beta_real(x, 1, R), F.beta_numeric(x, 1, R), rel_tol=1e-6)
    assert math.isclose(F.beta_real(.3, 1, 1), F.beta(.3, 1))


def test_channel_loss_by_hand():        # 40 gpm: 0.01 * 40^1.7 = 5.29 psi
    assert math.isclose(P.channel_loss(40 * P.GPM), 5.29 * P.PSI, rel_tol=2e-3)


def test_element_gives_back_the_data_sheet():
    d = P.from_data_sheet()
    e = P.element(d["qf"], 2000, 225 * P.PSI, 25)
    assert math.isclose(e["qp"] * 24, 40, rel_tol=2e-3)
    assert math.isclose(1 - e["cp"] / 2000, .995, abs_tol=2e-4)


def test_array_balances():
    p, res = P.project(12, .75, 1000, 15)
    t = P.totals(res)
    assert math.isclose(t["qp"] + t["qc"], 16, rel_tol=1e-6)
    assert math.isclose(t["qp"] * t["cp"] + t["qc"] * t["cc"], 16000, rel_tol=1e-6)


def test_published_array():
    """Another program (the maker's): permeability fitted to its inlet pressure only."""
    ff = 0.685
    qp, p, res = P.published(ff)
    assert p == pytest.approx(1590, rel=.02)
    assert qp * 24 / 18 == pytest.approx(22, rel=.05)
    assert res[1][1][-1]["qp"] * 24 == pytest.approx(12.5, rel=.15)


def test_silica_by_hand():
    assert S.silica_solubility(25) == pytest.approx(60080 * 10 ** (-.26 - 731 / 298.15))
    assert 110 < S.silica_solubility(25) < 125
    Y = S.highest_recovery(20, S.silica_solubility(15), 15)
    b = P.project(12, Y, 1000, 15)[1][-1][1][-1]["beta"]
    assert math.isclose(Y, 1 - b * 20 / S.silica_solubility(15), rel_tol=1e-5)


def test_layer_resistance():
    assert math.isclose(G.flow_factor(2, .5), .5)


def test_normalisation_finds_a_known_ageing():
    """The solver ages the membrane by a known factor; the hand method must find it."""
    q0, _, l0 = G.solver_day(25)
    for ff in (1, .85):
        q1, *_ = G.solver_day(17, ff=ff)
        assert G.normalised(q0, 25, l0, q1, 17)[0] / q0 == pytest.approx(ff, abs=.015)


def test_film_model_in_cold_water():
    b, d = F.beta_film(4.22, 12.2, 15)
    assert d["nu"] == pytest.approx(1.14e-6, rel=.01)
    assert 1.2 < b < 1.26
    assert S.highest_recovery(20, S.silica_solubility(15), 15, film=F.DIFF_SI) < .75
