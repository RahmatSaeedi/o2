"""Verification of if97.py; the TABLE values were extracted by program from the release."""
import math

import pytest

from steam import if97
from steam import (liquid, p_sat, saturated, superheat_after_throttling, t_sat, throttle,
                   vapour, wet)

# (T in K, p in MPa): v m3/kg, h and u kJ/kg, s and cp kJ/(kg K), w m/s
TABLE5 = {
    (300, 3): dict(v=0.100215168e-2, h=0.115331273e3, u=0.112324818e3, s=0.392294792, cp=0.417301218e1, w=0.150773921e4),
    (300, 80): dict(v=0.971180894e-3, h=0.184142828e3, u=0.106448356e3, s=0.368563852, cp=0.401008987e1, w=0.163469054e4),
    (500, 3): dict(v=0.120241800e-2, h=0.975542239e3, u=0.971934985e3, s=0.258041912e1, cp=0.465580682e1, w=0.124071337e4),
}
TABLE15 = {
    (300, 0.0035): dict(v=0.394913866e2, h=0.254991145e4, u=0.241169160e4, s=0.852238967e1, cp=0.191300162e1, w=0.427920172e3),
    (700, 0.0035): dict(v=0.923015898e2, h=0.333568375e4, u=0.301262819e4, s=0.101749996e2, cp=0.208141274e1, w=0.644289068e3),
    (700, 30): dict(v=0.542946619e-2, h=0.263149474e4, u=0.246861076e4, s=0.517540298e1, cp=0.103505092e2, w=0.480386523e3),
}
TABLE35 = {300: 0.353658941e-2, 500: 0.263889776e1, 600: 0.123443146e2}
TABLE36 = {0.1: 0.372755919e3, 1: 0.453035632e3, 10: 0.584149488e3}


def same9(got, want):
    """Equal to all nine printed digits (half a unit of the ninth digit, plus rounding)."""
    unit = 10.0 ** (math.floor(math.log10(abs(want))) + 1 - 9)
    assert abs(got - want) <= 0.5001 * unit, (got, want)


@pytest.mark.parametrize("region, table", [(if97._region1, TABLE5), (if97._region2, TABLE15)],
                         ids=["Table5", "Table15"])
def test_basic_equations(region, table):
    assert len(table) == 3
    for (T, p), want in table.items():
        state, w = region(p, T)
        for name, value in want.items():
            same9(w if name == "w" else getattr(state, name), value)


def test_table35_and_36():
    for T, p in TABLE35.items():
        same9(if97._region4_p(T), p)
    for p, T in TABLE36.items():
        same9(if97._region4_T(p), T)


def test_public_functions_agree_with_tables():
    want = TABLE5[(500, 3)]
    assert liquid(3000, 500 - 273.15).h == pytest.approx(want["h"], rel=1e-8)
    want = TABLE15[(300, 0.0035)]
    assert vapour(3.5, 300 - 273.15)._asdict() == pytest.approx(
        {k: v for k, v in want.items() if k != "w"}, rel=1e-8)
    assert p_sat(500 - 273.15) == pytest.approx(TABLE35[500] * 1000, rel=1e-8)
    assert t_sat(1000) == pytest.approx(TABLE36[1] - 273.15, abs=1e-6)


def test_fixed_points_of_the_release():
    # Eqs. (8) to (10): triple point; Eqs. (2), (3): critical point; Section 8.2: 0 C
    assert p_sat(0.01) == pytest.approx(0.611657, abs=5e-7)
    q = saturated(t=0.01)
    assert q.hf == pytest.approx(0.611783e-3, abs=5e-9)
    # Eq. (7) itself gives s' = -6.2e-8 here, not exactly 0; a constant offset of that size
    # in our coefficients would break the nine digits of Table 5
    assert abs(q.sf) < 1e-7 and abs(liquid(q.p, 0.01).u) < 1e-7
    assert p_sat(647.096 - 273.15) == pytest.approx(22064, abs=1e-3)
    assert p_sat(0) == pytest.approx(0.611213, abs=5e-7)


def test_table44_consistency_on_saturation_line():
    dg = []
    for k in range(3001):
        q = saturated(t=350 * k / 3000)
        T = q.t + 273.15
        d = (q.hf - T * q.sf) - (q.hg - T * q.sg)
        dg.append(d)
        assert abs(d / (q.vg - q.vf) / q.p) * 100 <= 0.0070   # delta p_s, first order, %
    assert max(map(abs, dg)) <= 0.0125
    assert math.sqrt(sum(d * d for d in dg) / len(dg)) <= 0.0065


def test_backward_and_edges():
    for t in (0, 0.01, 20, 99.6, 121.1, 134, 180, 300, 350, 370):
        assert t_sat(p_sat(t)) == pytest.approx(t, abs=1e-6)
    for p in (1, 7, 101.325, 304.0, 800, 1000, 16000):
        q = saturated(p=p)
        assert vapour(p, t_sat(p)).h == q.hg
        assert liquid(p, t_sat(p)).h == q.hf


def test_identities():
    # cp = dh/dT and u = h - p v, by independent arithmetic
    for f, p, t in ((liquid, 500, 80), (vapour, 300, 180), (vapour, 800, 350)):
        a = f(p, t)
        assert (f(p, t + .01).h - f(p, t - .01).h) / .02 == pytest.approx(a.cp, rel=1e-6)
        assert a.u == pytest.approx(a.h - p * a.v, rel=1e-9)


def test_wet():
    q = saturated(p=300)
    assert wet(300, 0).h == q.hf and wet(300, 1).h == pytest.approx(q.hg)
    m = wet(300, 0.95)
    assert m.h == pytest.approx(0.05 * q.hf + 0.95 * q.hg)
    assert m.v == pytest.approx(0.05 * q.vf + 0.95 * q.vg)


def test_throttle():
    r = throttle(800, 300, chi1=1)
    assert r.phase == "superheated" and r.superheat > 0
    assert vapour(300, r.t).h == pytest.approx(saturated(p=800).hg, abs=1e-8)
    assert superheat_after_throttling(800, 300, chi1=1) == r.t
    r = throttle(800, 300, chi1=0.95)
    assert r.phase == "wet" and wet(300, r.chi).h == pytest.approx(wet(800, 0.95).h)
    assert throttle(800, 100, t1=160).phase == "wet"       # hot liquid flashes
    assert throttle(800, 100, t1=20).phase == "liquid"
    assert throttle(30000, 100, t1=20).phase == "liquid"   # inlet above critical pressure
    assert throttle(800, 800, t1=200).t == pytest.approx(200, abs=1e-8)
    assert throttle(800, 800, chi1=1).t == pytest.approx(t_sat(800), abs=1e-8)


@pytest.mark.parametrize("call", [
    lambda: p_sat(-1), lambda: p_sat(374), lambda: p_sat(float("nan")), lambda: t_sat(0.5),
    lambda: t_sat(22100), lambda: liquid(100, 120), lambda: liquid(100001, 20),
    lambda: liquid(20000, 351), lambda: vapour(300, 120), lambda: vapour(0, 120),
    lambda: vapour(100, 801), lambda: vapour(17000, 400), lambda: saturated(),
    lambda: saturated(p=100, t=100), lambda: saturated(t=351), lambda: wet(300, 1.01),
    lambda: throttle(300, 800, chi1=1), lambda: throttle(800, 300),
    lambda: throttle(800, 300, t1=t_sat(800)),
    lambda: superheat_after_throttling(800, 300, chi1=0.9)])
def test_out_of_range(call):
    with pytest.raises(ValueError):
        call()
