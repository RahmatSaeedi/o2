"""Chapter 13: osmotic pressure, water flux and salt flux through a membrane.

Units: pressure MPa, flux L/(m2 h), concentration g/L, temperature C, molality mol/kg.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import load_constants  # noqa: E402

_K = load_constants()


def constant(name):
    return _K[name]["value"]


R = constant("gas_constant")
M_NACL = constant("molar_mass_sodium_chloride")          # g/mol
RHO_W = 0.99705                                          # kg/L at 25 C (steam package, tested)

# Hamer and Wu 1972, Table 16 and eq. 3.11 (NaCl in water, 25 C)
_A, _B, _BETA, _C, _D = 0.5108, 1.4495, 2.0442e-2, 5.7927e-3, -2.8860e-4


def osmotic_coefficient(m):
    """Osmotic coefficient of NaCl at 25 C and molality m (mol/kg)."""
    if m <= 0:
        return 1.0
    y = 1 + _B * math.sqrt(m)
    debye = _A / (_B ** 3 * m) * (y - 2 * math.log(y) - 1 / y)
    return 1 - math.log(10) * (debye - _BETA * m / 2 - 2 / 3 * _C * m ** 2 - 3 / 4 * _D * m ** 3)


def molality(c):
    """NaCl, g/L -> mol/kg water; the volume of the salt is left out (dilute water)."""
    return c / M_NACL / RHO_W


def van_t_hoff(c_ions, t=25.0):
    """Osmotic pressure (MPa) of an ideal dilute solution; c_ions in mol/L of all particles."""
    return R * (t + 273.15) * c_ions / 1000


# [start: osmotic]
def osmotic_pressure(c, t=25.0):
    """Osmotic pressure (MPa) of c g/L NaCl; osmotic coefficient at 25 C."""
    return osmotic_coefficient(molality(c)) * van_t_hoff(2 * c / M_NACL, t)
# [end: osmotic]


def water_flux(a, dp, c, t=25.0, rejection=1.0):
    return a * (dp - rejection * osmotic_pressure(c, t))


def permeate(b, jw, c):
    """Permeate concentration, same unit as c: c_p = B c / (J_w + B)."""
    return b * c / (jw + b)


def concentration_factor(y, r):
    return (1 - (1 - r) * y) / (1 - y)


def from_data_sheet(flow_m3d, area, dp, c, y, r):
    """Apparent A_w and B_s from one test point; plain mean of feed and concentrate."""
    jw = flow_m3d * 1000 / 24 / area
    cm = c * (1 + concentration_factor(y, r)) / 2
    cp = (1 - r) * c
    a = jw / (dp - osmotic_pressure(cm) + osmotic_pressure(cp))
    return {"jw": jw, "cm": cm, "cp": cp, "a": a, "b": jw * cp / (cm - cp)}


def factor_a(t):
    """FilmTec temperature correction factor of the water permeability."""
    k = constant("filmtec_tcf_above_25c") if t >= 25 else constant("filmtec_tcf_below_25c")
    return math.exp(k * (1 / 298 - 1 / (273 + t)))


T1, T2 = 278.15, 303.15                                  # An et al. 2023: 5 and 30 C


def slope(ratio):
    """k in ratio = exp(k (1/T1 - 1/T2)), kelvin."""
    return math.log(ratio) / (1 / T1 - 1 / T2)


def factor_b(t):
    """Salt permeability against 25 C, from the measured ratio between 5 and 30 C."""
    return math.exp(slope(constant("salt_permeability_ratio_5_to_30c")) * (1 / 298.15 - 1 / (t + 273.15)))


SHEET = from_data_sheet(constant("bw30_test_permeate_flow"), constant("bw30_active_area"),
                        constant("bw30_test_pressure"), constant("bw30_test_feed_nacl"),
                        constant("bw30_test_recovery"), constant("bw30_salt_rejection"))
AREA, FEED, LIMIT = 0.0140, 2.0, 0.015                   # test cell (teaching): m2, g/L, g/L


def cell(dp, t=25.0, a=SHEET["a"], b=SHEET["b"]):
    """(water flux, permeate mg/L, permeate flow L/h) of the test cell."""
    jw = water_flux(a * factor_a(t), dp, FEED, t)
    return jw, 1000 * permeate(b * factor_b(t), jw, FEED), jw * AREA


def least_pressure(cp=LIMIT, t=25.0, a=SHEET["a"], b=SHEET["b"], c=FEED):
    """Pressure (MPa) at which the permeate has cp g/L."""
    return osmotic_pressure(c, t) + b * factor_b(t) / (a * factor_a(t)) * (c / cp - 1)


def halving_with_polarisation(k, dp=1.5):
    """c_p(dp/2)/c_p(dp) of the cell when the wall has c exp(J_w/k), k in L/(m2 h); A_w and B_s refitted to the sheet."""
    wall = SHEET["cm"] * math.exp(SHEET["jw"] / k)
    a = SHEET["jw"] / (constant("bw30_test_pressure") - osmotic_pressure(wall) + osmotic_pressure(SHEET["cp"]))
    b = SHEET["jw"] * SHEET["cp"] / (wall - SHEET["cp"])

    def permeate_at(p):
        low, high = 0.0, a * p
        for _ in range(80):
            j = (low + high) / 2
            if a * (p - osmotic_pressure(FEED * math.exp(j / k))) > j:
                low = j
            else:
                high = j
        return permeate(b, j, FEED * math.exp(j / k))
    return permeate_at(dp / 2) / permeate_at(dp)


def leak_line(b, delta, a, pi):
    """Slope of c_p against c/J_w with leak flux delta A_w dP: B_s + delta A_w pi (the intercept is delta c)."""
    return b + delta * a * pi
