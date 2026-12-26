"""Tests of chapter 12. Each names what differs from the program it checks."""
import math
import sys

import pytest

sys.path.insert(0, __file__.rsplit("test_", 1)[0])
import ch12_field as f  # noqa: E402
import ch12_water as w  # noqa: E402


def test_constants_at_25():
    # printed values of the sources, not the fitted expressions
    for name, value, tol in (("calcite", 8.480, .001), ("K1", 6.352, .001), ("K2", 10.329, .001), ("Kw", 13.995, .01),
                             ("KH", 1.468, .001), ("gypsum", 4.55, .01), ("silica", 2.71, .01), ("barite", 9.88, .01)):
        assert w.pk(name, 25) == pytest.approx(value, abs=tol)
    assert w.pairs(25)[("Ca", "HCO3", 1)] == pytest.approx(1.11, abs=.07)
    assert w.debye_a(25) == pytest.approx(.509, abs=.001)


def test_conductivity_of_six_measured_waters():
    # independent: conductivities measured by the USGS laboratories. The rule is close for the
    # three dilute waters and too low for the others: the text says so
    ratio = {k: w.conductivity(mg)[1] / measured - 1 for k, (mg, measured) in w.REAL.items()}
    assert all(abs(ratio[k]) < .03 for k in ("Waukesha", "Parkersburg", "Table 12 no 4"))
    assert -.17 < min(ratio.values()) < -.16 and max(ratio.values()) < .03
    assert all(abs(w.balance(mg)[2]) < 3 for mg, _ in w.REAL.values())


def test_index_from_co2_is_the_same_index():
    # algebra only: both routes use the same constants
    n = w.millimoles(w.WELL)
    i = w.ionic_strength(n)
    co2, hco3, _ = w.carbonate(n["HCO3"], w.PH_FIELD, i)
    assert w.index_from_co2(n["Ca"], hco3, co2, i) == pytest.approx(w.PH_FIELD - w.saturation_ph(n["Ca"], hco3, i), abs=1e-9)


def test_balance_by_hand():
    c, a, _ = w.balance({"Ca": 40.08, "Na": 22.9898, "Cl": 3 * 35.453})
    assert (c, a) == pytest.approx((3, 3))


def test_carbonate_equations_hold():
    # puts the result back into mass action, charge and mass balance
    n = w.millimoles(w.WELL)
    i = w.ionic_strength(n)
    co2, hco3, co3 = (x * 1e-3 for x in w.carbonate(n["HCO3"], 7.9, i))
    g1, g2 = 10 ** w.log_gamma(1, i, w.debye_a(25)), 10 ** w.log_gamma(2, i, w.debye_a(25))
    assert -math.log10(10 ** -7.9 * hco3 * g1 / co2) == pytest.approx(w.pk("K1", 25), abs=1e-9)
    assert -math.log10(10 ** -7.9 * co3 * g2 / (hco3 * g1)) == pytest.approx(w.pk("K2", 25), abs=1e-9)
    total = (co2 + hco3 + co3) * 1e3
    assert w.ph_from(n["HCO3"], total, i) == pytest.approx(7.9, abs=1e-6)


def test_saturation_two_routes():
    # hand route takes all alkalinity as HCO3-; second route uses the calculated CO3, no pairs
    n = w.millimoles(w.WELL)
    i = w.ionic_strength(n)
    for ph in (w.PH_FIELD, w.PH_LAB):
        co3 = w.carbonate(n["HCO3"], ph, i)[2]
        g2 = 10 ** w.log_gamma(2, i, w.debye_a(25))
        si = math.log10(n["Ca"] * 1e-3 * g2 * co3 * 1e-3 * g2) + w.pk("calcite", 25)
        assert ph - w.saturation_ph(n["Ca"], n["HCO3"], i) == pytest.approx(si, abs=.02)


def test_ion_pairs_lower_the_index_a_little():
    si = w.full(w.WELL, ph=w.PH_FIELD)[1]["calcite"]
    n = w.millimoles(w.WELL)
    hand = w.PH_FIELD - w.saturation_ph(n["Ca"], n["HCO3"], w.ionic_strength(n))
    assert 0 < hand - si < .1


def test_calcite_in_pure_water_with_air():
    # literature-free check: solve Ca-CO2-H2O with the charge balance by hand cubic
    # 2[Ca] = [HCO3], Ca = (Ksp K1 KH p /(4 K2))^(1/3) without activity coefficients
    p = 420e-6
    k = {n: 10 ** -w.pk(n, 25) for n in ("calcite", "K1", "K2", "KH")}
    ca = (k["calcite"] * k["K1"] * k["KH"] * p / (4 * k["K2"])) ** (1 / 3)
    si = w.full({"Ca": ca * 40080, "HCO3": 2 * ca * 61017}, co2=k["KH"] * p * 1e3)[1]["calcite"]
    assert si == pytest.approx(0, abs=.15)          # activity and pairs lower it


def test_debye_slope_from_first_principles():
    e, eps, kt, na = 1.602176634e-19, 78.38 * 8.8541878128e-12, 1.380649e-23 * 298.15, 6.02214076e23
    ell = math.sqrt(eps * kt / (2 * na * e * e * 1000))          # I = 1 mol/L
    assert e * e / (8 * math.pi * eps * kt * ell) / math.log(10) == pytest.approx(.51, abs=.003)


def test_sdi_from_time_stepping():
    # steps the filter resistance in time instead of the closed form
    a, b, v, t, dt = 40., 1., 0., 0., .01
    while t < 900:
        v += dt / (a + 2 * b * v)
        t += dt
    assert 100 / 15 * (1 - a / (a + 2 * b * v)) == pytest.approx(f.sdi_cake(a, b), rel=1e-3)
    assert f.sdi_cake(40, 1.) == pytest.approx(3, abs=.1)         # maker: MFI 1 about SDI 3


def test_chlorine():
    assert f.hocl(6.5) == pytest.approx(.9, abs=.03)              # maker: 90 %
    assert f.M_CL2 / f.M_N == pytest.approx(5.06, abs=.01)
    assert 1.5 * f.M_CL2 / f.M_N == pytest.approx(7.6, abs=.02)   # EPA: 7.6 to 1
