"""Every formula of chapter 4 against a hand calculation or a second route."""
import math

import pytest

from ch04 import ch04_states as C
from steam import p_sat, saturated, t_sat, throttle, vapour, wet


def test_atmosphere_against_step_by_step_weight():
    """Second route: add the weight of 1 m layers of air instead of integrating."""
    p, z = C.P0 * 1000, 0.5
    marks = {}
    while z < 1791:
        T = 288.15 - 0.0065 * z
        p -= p * 0.0289644 / (8.314462618 * T) * 9.80665
        marks[int(z + 0.5)] = p / 1000
        z += 1
    assert marks[920] == pytest.approx(C.atmosphere(920), abs=0.01)
    assert marks[1791] == pytest.approx(C.atmosphere(1791), abs=0.02)
    assert C.atmosphere(0) == C.P0


def test_isothermal_limit():
    assert C.isothermal_atmosphere(8434.5) == pytest.approx(101.325 / math.e, rel=1e-4)
    assert C.isothermal_atmosphere(100) == pytest.approx(C.atmosphere(100), rel=1e-4)


def test_table_values_of_the_release():
    assert p_sat(300 - 273.15) == pytest.approx(3.53658941, rel=1e-8)
    assert t_sat(100) == pytest.approx(372.755919 - 273.15, abs=1e-5)


def test_clausius_clapeyron_against_the_saturation_equation():
    """IF97 fits the saturation line apart from h and v, so the two could disagree."""
    for t in (60, 100, 128, 134, 160):
        num = (p_sat(t + .01) - p_sat(t - .01)) / .02
        assert C.slope(t) == pytest.approx(num, rel=2e-3)


def test_entropy_of_evaporation():
    for t in (60, 134, 180):
        s = saturated(t=t)
        assert s.hfg / (t + 273.15) == pytest.approx(s.sg - s.sf, rel=2e-4)


def test_enthalpy_from_heating_in_small_steps():
    """h of the liquid from the sum of cp dT at constant pressure."""
    from steam import liquid
    p, n = p_sat(134), 1140
    total = sum(liquid(p, 20 + (i + .5) * 114 / n).cp * 114 / n for i in range(n))
    assert total == pytest.approx(saturated(t=134).hf - liquid(p, 20).h, rel=1e-5)


def test_wet_steam_by_adding_the_masses():
    s = saturated(t=134)
    m_v, m_l = 9.7, 0.3
    w = wet(s.p, 0.97)
    assert (m_v * s.vg + m_l * s.vf) / 10 == pytest.approx(w.v)
    assert (m_v * s.hg + m_l * s.hf) / 10 == pytest.approx(w.h)


def test_throttling_by_hand():
    a, b = saturated(p=500), saturated(p=320)
    assert throttle(500, 320, chi1=.97).chi == pytest.approx((a.hf + .97 * a.hfg - b.hf) / b.hfg)
    out = throttle(500, 320, chi1=1)
    assert vapour(320, out.t).h == pytest.approx(a.hg, abs=1e-6)
    assert vapour(320, out.t).s > a.sg                       # entropy rises


def test_dryness_measurement_returns_the_dryness():
    pH = C.atmosphere(C.HERAT)
    t = throttle(500, pH, chi1=.98).t
    assert C.dryness_from_throttling(500, pH, t) == pytest.approx(.98, abs=1e-6)


def test_air_with_the_real_density_of_steam():
    """Second route that can disagree: steam moles from the IF97 density (Z = 0.97), not from the gas law."""
    pH = C.atmosphere(C.HERAT)
    y = C.air_fraction(203, pH, 128)
    real = C.air_fraction_real_steam(203, pH, 128)
    assert real != pytest.approx(y, abs=1e-3)          # the two routes are not the same
    assert real == pytest.approx(y, abs=0.006)         # but well inside the uncertainty 0.016
    assert C.steam_temperature(203, pH, y) == pytest.approx(128, abs=1e-6)
    assert C.air_fraction(203, pH, t_sat(203 + pH)) == pytest.approx(0, abs=1e-9)


def test_air_mass_and_mole_fraction():
    assert C.air_mole_fraction(0.005) == pytest.approx(0.5 / 28.9644 / (0.5 / 28.9644 + 99.5 / 18.01528))


def test_why_throttling_dries():
    """Dryness gained = enthalpy released by vapour and by drops, over the latent heat."""
    a, b, x = saturated(p=500), saturated(p=320), .97
    vap, drops = x * (a.hg - b.hg), (1 - x) * (a.hf - b.hf)
    assert (vap + drops) / b.hfg == pytest.approx(throttle(500, 320, chi1=x).chi - x, abs=1e-9)
    assert vap / (vap + drops) == pytest.approx(0.904, abs=0.001)


def test_gauge_and_altitude():
    assert t_sat(203 + 101.325) == pytest.approx(134, abs=0.05)
    assert C.steam_temperature(203, C.atmosphere(920)) < t_sat(203 + 101.325)
