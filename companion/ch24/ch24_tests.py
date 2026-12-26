"""Chapter 24: the three physical steam tests: dryness value, superheat, non-condensable gas."""
from __future__ import annotations

import math

try:
    from ch24.ch24_supply import K, M_W, R, liquid, p_sat, saturated, t_sat, vapour
except ImportError:
    from ch24_supply import K, M_W, R, liquid, p_sat, saturated, t_sat, vapour

C_W = 4.18              # kJ/(kg K), as in the test method
A_FLASK = 0.24          # kJ/K, heat capacity of flask, bung and pipes (SHTM 2010-3, table A1)


# [start: dryness]
def dryness_value(t0, t1, ts, mw, mc, a=A_FLASK):
    """Dryness value from the flask test (C, kg)."""
    latent = saturated(t=ts).hfg
    return (t1 - t0) * (C_W * mw + a) / (latent * mc) - C_W * (ts - t1) / latent
# [end: dryness]


def flask(chi, t0, t1, ts, mw, a=A_FLASK):
    """Second route: condensate mass needed for a given dryness, from enthalpies of IF97."""
    h_steam = saturated(t=ts).hf + chi * saturated(t=ts).hfg
    h0, h1 = liquid(101.325, t0).h, liquid(101.325, t1).h
    return (mw * (h1 - h0) + a * (t1 - t0)) / (h_steam - h1)


def dryness_uncertainty(t0, t1, ts, mw, mc, u):
    """Contributions |dD/dx| u(x) and their root sum of squares; u is a dict."""
    base = dict(t0=t0, t1=t1, ts=ts, mw=mw, mc=mc, a=A_FLASK)
    parts = {}
    for k, ux in u.items():
        hi, lo = dict(base), dict(base)
        hi[k] += ux
        lo[k] -= ux
        parts[k] = abs(dryness_value(**hi) - dryness_value(**lo)) / 2
    return parts, math.sqrt(sum(v * v for v in parts.values()))


def mean_uncertainty(parts, fixed, n=3):
    """Uncertainty of the mean of n tests when the inputs named in `fixed` repeat the same error."""
    return math.sqrt(sum(v * v / (1 if k in fixed else n) for k, v in parts.items()))


def flask_calibration(mw, t_hot, t_cold, a=A_FLASK):
    """Hot water poured into the cold flask: common end temperature (C)."""
    return (C_W * mw * t_hot + a * t_cold) / (C_W * mw + a)


def calibration_uncertainty(mw, t_hot, t_cold, u_hot, u_cold, u_end, a=A_FLASK):
    """u(C_f) from C_f = c mw (t_hot - t_end) / (t_end - t_cold); uncertainty of the mass neglected."""
    te = flask_calibration(mw, t_hot, t_cold, a)
    k, up, down = C_W * mw, t_hot - te, te - t_cold
    return math.sqrt((k / down * u_hot) ** 2 + (k * up / down ** 2 * u_cold) ** 2
                     + (k * (down + up) / down ** 2 * u_end) ** 2)


def choked_flow(p, t, bore_mm, k=1.3):
    """Mass flow (kg/s) of steam through the hole of the pitot tube, ideal gas, choked."""
    rs = R / M_W
    flux = p * 1000 * math.sqrt(k / (rs * (t + K))) * (2 / (k + 1)) ** ((k + 1) / (2 * (k - 1)))
    return flux * math.pi / 4 * (bore_mm / 1000) ** 2


# --------------------------------------------------------------- gas
KH = {"N2": (-9.67578, 4.72162, 11.70585), "O2": (-9.44833, 4.43822, 11.42005), "CO2": (-8.55445, 4.01195, 9.52345)}
AIR = {"N2": 0.79, "O2": 0.21}


def henry(gas, t):
    """Henry constant (kPa): fugacity over mole fraction in the water (IAPWS G7-04, eq. 3)."""
    a, b, c = KH[gas]
    tr = (t + K) / 647.096
    tau = 1 - tr
    return p_sat(t) * math.exp(a / tr + b * tau ** 0.355 / tr + c * tr ** -0.41 * math.exp(tau))


def dissolved_air(t, p_atm):
    """mol of air in 1 kg of water in equilibrium with moist air at t and p_atm."""
    dry = max(p_atm - p_sat(t), 0.0)
    return sum(y * dry / henry(g, t) for g, y in AIR.items()) / M_W


def gas_left(mol, mol_air, t, p, gas="CO2", water=0.1):
    """mol of a soluble gas that stays gas over `water` kg at t, p; mol_air is not dissolved (Henry balance)."""
    lo, hi = 0.0, mol
    for _ in range(80):
        m = (lo + hi) / 2
        dissolved = m / (m + mol_air) * (p - p_sat(t)) / henry(gas, t) * water / M_W
        lo, hi = (m, hi) if m + dissolved < mol else (lo, m)
    return lo


def gas_volume(mol, t, p):
    """mL of dry gas for the given mol at t, p."""
    return mol * R * (t + K) / (p * 1000) * 1e6


def moles_fraction(ml_per_100ml, t, p):
    """Mole fraction of gas in the steam that gives ml_per_100ml of gas per 100 g of condensate."""
    n = ml_per_100ml * 1e-6 * p * 1000 / (R * (t + K))
    return n / (n + 0.1 / M_W)


def samples_needed(share, confidence):
    """Random samples to meet at least once a fault that is present during `share` of the time."""
    return math.log(1 - confidence) / math.log(1 - share)
