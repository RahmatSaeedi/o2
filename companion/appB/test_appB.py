"""Appendix B: interpolation, transport properties and the printed tables."""
import math
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import appB_compare as cmp  # noqa: E402
import appB_interp as m  # noqa: E402
import appB_tables as tab  # noqa: E402
from appB_transport import conductivity, saturated_transport  # noqa: E402
from bookdata import read  # noqa: E402
from steam import p_sat, saturated, t_sat, vapour  # noqa: E402


def test_conductivity_against_the_check_table_of_the_release():
    # IAPWS R15-11, Table 4 (mW/(m K)); there the critical enhancement is zero
    for T, rho, k in ((298.15, 0, 18.4341883), (298.15, 998, 607.712868), (298.15, 1200, 799.038144),
                      (873.15, 0, 79.1034659)):
        assert conductivity(T, rho) * 1000 == pytest.approx(k, rel=2e-8)


def test_against_nist():
    limits = {"p": .03, "vl": .003, "vv": .05, "cpl": .2, "cpv": .3, "mul": .02, "muv": .02, "kl": .3, "kv": .3,
              "hl": .2, "hv": .2, "sl": .001, "sv": .001, "v 400 kPa": .05, "h 400 kPa": .2, "s 400 kPa": .001,
              "cp 400 kPa": .3}
    found = cmp.differences()
    assert set(found) == set(limits)
    for name, (d, _) in found.items():
        assert d < limits[name], name


def test_interpolation_by_hand():
    assert m.between(2, 0, 10, 100, 200) == pytest.approx(120)
    assert m.between(4, 2, 8, 6, 1.5, m.inverse) == pytest.approx(3)          # y = 12/x exactly
    for x, y in ((130, 5), (135, 7)):                                         # exact at both rows
        assert m.between(x, 130, 135, 5, 7, m.inverse_kelvin, math.log, math.exp) == pytest.approx(y)


def test_error_formula():
    f = lambda x: x ** 2                                                      # y'' = 2 everywhere  # noqa: E731
    assert m.between(3, 1, 6, 1, 36) - f(3) == pytest.approx(.5 * 2 * (3 - 1) * (6 - 3))
    g = lambda x: 1 / x                                                       # noqa: E731
    assert m.between(310, 300, 320, g(300), g(320)) - g(310) == pytest.approx(g(310) / 310 ** 2 * 100, rel=2e-3)
    # half the step, a quarter of the error
    e10, e5 = m.worst(p_sat, [130, 140])[0], m.worst(p_sat, [130, 135])[0]
    assert e10 / e5 == pytest.approx(4, rel=.08)


def test_gas_error():
    assert m.gas_error(150, 100, 200) == pytest.approx(m.between(150, 100, 200, 1 / 100, 1 / 200) * 150 - 1)
    q = m.ratio(.01)
    assert m.gas_error((1 + q) / 2, 1, q) == pytest.approx(.01)


def test_two_way_error_adds():
    f = lambda t, p: t ** 2 + 3 * p ** 2                                      # noqa: E731
    low, high = (m.between(3, 1, 6, f(1, p), f(6, p)) for p in (10, 20))
    assert m.between(14, 10, 20, low, high) - f(3, 14) == pytest.approx(2 * 3 + 3 * 4 * 6)


def test_clapeyron_line_and_gas_law():
    """ln P against 1/T: slope -h_fg/R_w; v against 1/P: slope R_w T. Both a few per cent off."""
    for t in (60, 100, 134, 180):
        a, b = saturated(t=t - .01), saturated(t=t + .01)
        s = (math.log(b.p) - math.log(a.p)) / (1 / (b.t + 273.15) - 1 / (a.t + 273.15))
        gas = -saturated(t=t).hfg / .461526
        assert 1 < s / gas < 1.09
    assert vapour(400, 160).v * 400 / (.461526 * 433.15) == pytest.approx(1, abs=.05)


def test_opening():
    o = m.opening()
    assert o["true"] == vapour(300 + read("design", "atmospheric_pressure_kabul"), 146).v
    assert abs(o["inv"] / o["true"] - 1) < 3e-4 and .01 < o["lin"] / o["true"] - 1 < .015
    assert m.speed(380, o["true"]) < 25 < m.speed(380, o["wrong"])
    assert m.speed(3600, 1, math.sqrt(4 / math.pi)) == pytest.approx(1)


def test_errors_cover_every_printed_row():
    """The table of errors must see the first rows, where the errors are largest."""
    assert m.P_ROWS == tab.pressure_rows() and m.P_ROWS[0] == 1 and m.T_ROWS[0] == 0.01
    found = {n: (a, b) for n, a, b in m.error_rows()}
    assert found["P: v_v"][0][0] == pytest.approx(100 * m.gas_error(1.5, 1, 2), abs=1.1)   # gas law: 12.5 %
    assert found["P: v_v"][0][1] < 2 and found["P: h_l"][0][1] < 2


def test_wet_inlet_of_a_valve():
    chi = m.chi_dry(800, 400)
    a, b = saturated(p=800), saturated(p=400)
    assert a.hf + chi * a.hfg == pytest.approx(b.hg)
    assert m.throttle(800, 400, chi1=chi + .001).phase == "superheated"
    assert m.throttle(800, 400, chi1=chi - .001).phase == "wet"


def test_point_between_the_saturation_line_and_the_next_column():
    p = m.opening()["p"]
    assert t_sat(p) < 142.5 < t_sat(400)
    assert m.near_saturation(p, 142.5, 300, 400, 150) == pytest.approx(vapour(p, 142.5).v, rel=3e-4)


def test_sig():
    assert [tab.sig(x) for x in (206.0, 0.611657, 1.67186, 28.186, .0483, 1554.7)] == [
        "206.00", "0.61166", "1.6719", "28.186", "0.048300", "1554.7"]


def test_printed_tables_are_the_program_output():
    for name, make in tab.TABLES.items():
        with open(tab.path(name), encoding="utf-8") as fh:
            assert fh.read() == tab.NOTE + make(), name


def test_printed_numbers_read_back():
    """Independent of the writer: read the printed file as a reader does."""
    text = open(tab.path("b-pressure"), encoding="utf-8").read().replace("*", "")
    rows = [[float(x) for x in s.strip("| ").split("|")] for s in text.splitlines() if re.match(r"\| [\d.]+ \|", s)]
    assert len(rows) == len(tab.pressure_rows()) and [r[0] for r in rows] == sorted(r[0] for r in rows)
    for p, t, vv, hl, hfg, hv, sl, sv in rows:
        assert t == pytest.approx(t_sat(p), abs=.006)
        assert hl + hfg == pytest.approx(hv, abs=.11)
        assert (hv - hl) / (t + 273.15) == pytest.approx(sv - sl, abs=4e-4)      # h_fg = T s_fg
        assert vv == pytest.approx(saturated(p=p).vg, rel=6e-5)


def test_liquid_transport():
    (rho, cp, mu, nu, k, pr), _ = saturated_transport(20)
    assert rho == pytest.approx(998.2, abs=.05) and mu == pytest.approx(1.0016e-3, rel=2e-4)
    assert pr == pytest.approx(cp * 1000 * mu / k) and nu == pytest.approx(mu / rho)
