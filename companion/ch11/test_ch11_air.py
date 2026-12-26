import math

import numpy as np

from ch11 import ch11_mixture as X
from ch11 import ch11_pack as K
from ch11 import ch11_tube as T
from steam import p_sat, saturated


def test_mixture_temperature_gives_back_the_partial_pressure():
    for y in (0.01, 0.1, 0.5):
        t = X.mixture_temperature(300, y)
        assert math.isclose(p_sat(t), (1 - y) * 300, rel_tol=1e-6)


def test_small_air_fraction_against_clausius_clapeyron():
    s = saturated(t=134)
    slope = s.hfg / ((s.vg - s.vf) * 407.15) / X.P_EXP            # exact slope, 1/K
    assert math.isclose(134 - X.mixture_temperature(X.P_EXP, .001), .001 / slope, rel_tol=.01)


def test_pulses_against_counting_moles():
    """Second route: moles of air and steam in a rigid chamber, step by step."""
    air, total = 1.0, 1.0                                   # in units of 101.3 kPa
    P = 101.325
    for k in range(4):
        air, total, P = air * X.P_VAC / P, total * X.P_VAC / P, X.P_VAC
        target = X.P_STEAM if k < 3 else X.P_EXP
        total, P = total * target / P, target
    assert math.isclose(air / total, X.air_after_pulses(4, X.P_VAC, X.P_STEAM, X.P_EXP), rel_tol=1e-9)
    assert math.isclose(X.air_after_pulses(1, 10, 100, 200), .05)


def test_film_without_air_layer_limit():
    q, yi, _ = X.condensation_flux(X.P_EXP, 1e-6, 124, 1e-4, 10)
    assert math.isclose(q, 100, rel_tol=.01)


def test_captured_air_by_small_steps():
    y, V, Vb, got = 1.0, .3, .287, 0.0
    n = 20000
    for _ in range(n):                                      # each small volume is replaced by pure steam
        got += y * Vb / n
        y *= 1 - Vb / n / V
    assert math.isclose(got, K.captured(1.0, Vb, V), rel_tol=1e-4)


def test_gaussian_against_random_walk():
    """Second route: particles drift inwards with s r/3 and take random steps."""
    rng, D, s, dt = np.random.default_rng(3), 1.2e-5, .1, .1
    x = rng.uniform(-.1, .1, (20000, 3))
    for _ in range(2400):
        x += -s * x / 3 * dt + math.sqrt(2 * D * dt) * rng.standard_normal(x.shape)
    assert math.isclose(x.var(), 3 * D / s, rel_tol=.03)
    for _ in range(150):
        x += math.sqrt(2 * D * dt) * rng.standard_normal(x.shape)
    assert math.isclose(x.var(), 3 * D / s + 2 * D * 15, rel_tol=.03)


def test_gaussian_holds_all_the_air():
    V, eps, w2 = 6e-6, .72, 7e-4
    yc = V / (eps * (2 * math.pi * w2) ** 1.5)
    r = np.linspace(0, .25, 4001)
    f = eps * yc * np.exp(-r * r / 2 / w2) * 4 * math.pi * r * r
    assert math.isclose(f.sum() * (r[1] - r[0]), V, rel_tol=1e-4)


def test_tube_against_series_solution():
    """Constant pressure: the classical series for diffusion into a slab."""
    L, D = .1, X.diffusivity(130, X.P_EXP)
    cyc = [(0, X.P_EXP), (120, X.P_EXP)]
    old = T.penetrate(L, cyc, air0=1.0, cells=100, dt=.25)
    # chamber fraction stays 1 in the program at constant pressure: nothing may change
    assert abs(old[0][-1, 2] - 1) < 1e-9
    # the solver with the open end held at pure steam
    n, r = 100, D * .25 / (L / 100) ** 2
    lo, mid, hi = np.full(n + 1, -r), np.full(n + 1, 1 + 2 * r), np.full(n + 1, -r)
    lo[0], hi[0], lo[-1], hi[-1], mid[-1] = 0, -2 * r, 0, 0, 1
    a = np.ones(n + 1)
    a[-1] = 0
    for _ in range(480):
        a = T.solve_tridiagonal(lo, mid, hi, a)
    Fo = D * 120 / L ** 2
    exact = sum(4 / math.pi * (-1) ** k / (2 * k + 1) * math.exp(-((2 * k + 1) * math.pi / 2) ** 2 * Fo)
                for k in range(20))
    assert abs(a[0] - exact) < .003


def test_condensate_by_hand():
    assert math.isclose(K.condensate(10, .47, 20, 134, 2162), 10 * .47 * 114 / 2162)


def test_gas_in_steam_by_hand():
    y, n = X.gas_in_steam(3.5)
    assert math.isclose(n, 101325 * 3.5e-6 / (8.314462618 * 293.15), rel_tol=1e-4)
    assert 2.5e-5 < y < 2.7e-5


def test_flushes_against_counting_moles():
    air, total, P = 1.0, 1.0, X.ATM                          # 10 times fill and vent, then the last fill
    for _ in range(10):
        total, P = total * 200 / P, 200
        air, total, P = air * 110 / P, total * 110 / P, 110
    total *= X.P_EXP / P
    assert math.isclose(air / total, X.air_after_flushes(10, 110, 200, X.P_EXP), rel_tol=1e-9)


def test_drying_against_small_steps():
    """Second route: the load and the water beside it cool in small steps, hfg of each step."""
    for Pd in (4, 7):
        mc, water, t, n = 10 * .47, K.condensate(10, .47, 20), 134.0, 2000
        start, h = water, (134 - saturated(p=Pd).t) / 2000
        for _ in range(n):
            water -= (mc + water * K.CW) * h / saturated(t=t - h / 2).hfg
            t -= h
        assert abs(water / start - K.water_left(Pd)[0]) < .003


def test_rising_pressure_gives_the_closed_form_at_constant_pressure():
    n, y = 4000, 3.3e-5
    P, load = [X.P_EXP] * (n + 1), [20 + 114 * i / n for i in range(n + 1)]
    share, drawn, w, yc = K.heat_with_rising_pressure(P, 240 / n, load, y)
    Vb = K.condensate(K.M, K.CP, 20) * K.S.vg
    D = X.diffusivity(134, X.P_EXP) / K.TAU
    assert math.isclose(drawn, Vb, rel_tol=1e-3)
    assert math.isclose(yc, K.centre_fraction(K.captured(y, Vb), Vb / (K.EPS * K.V_PACK) / 240, D, K.EPS, 15), rel_tol=5e-3)


def test_gas_in_the_steam_by_small_steps():
    """The pack keeps y_a V (1 - exp(-Vb/V)) + y_g Vb when the new steam brings the fraction y_g."""
    ya, yg, V, Vb, n, got = 3.3e-5, 2.6e-5, .3, .287, 20000, 0.0
    y = ya + yg
    for _ in range(n):
        got += y * Vb / n
        y += (yg - y) * Vb / n / V
    assert math.isclose(got, K.captured(ya, Vb, V) + yg * Vb, rel_tol=1e-3)


def test_box_flow_by_hand():
    q = 7.5 * .47 * 114 / 2162 * .598 / 240 + .030 / 304.2 * 294.2 / 240
    assert abs(q / (4.533e-6 * .02) / 1000 - 6.44) < .02
