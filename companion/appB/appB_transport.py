"""Appendix B: thermal conductivity of water and steam (IAPWS R15-11, key iapws_conductivity).

The critical enhancement of Eq. (18) is left out; test_appB.py compares the result with the
values of the NIST WebBook, which contain it. Viscosity (IAPWS R12-08) comes from chapter 6.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from ch06.ch06_flow import viscosity  # noqa: E402,F401
from steam import liquid, saturated, vapour  # noqa: E402

_L0 = (2.443221e-3, 1.323095e-2, 6.770357e-3, -3.454586e-3, 4.096266e-4)          # Table 1
_L1 = ((1.60397357, -0.646013523, 0.111443906, 0.102997357, -0.0504123634, 0.00609859258),     # Table 2
       (2.33771842, -2.78843778, 1.53616167, -0.463045512, 0.0832827019, -0.00719201245),
       (2.19650529, -4.54580785, 3.55777244, -1.40944978, 0.275418278, -0.0205938816),
       (-1.21051378, 1.60812989, -0.621178141, 0.0716373224, 0.0, 0.0),
       (-2.7203370, 4.57586331, -3.18369245, 1.1168348, -0.19268305, 0.012913842))


def conductivity(T, rho):
    """Thermal conductivity, W/(m K), at T (K) and rho (kg/m3), away from the critical point."""
    t, r = T / 647.096, rho / 322.0
    k0 = math.sqrt(t) / sum(c / t ** i for i, c in enumerate(_L0))
    s = sum((1 / t - 1) ** i * sum(c * (r - 1) ** j for j, c in enumerate(row)) for i, row in enumerate(_L1))
    return k0 * math.exp(r * s) / 1000


def saturated_transport(t):
    """(liquid, vapour) at saturation: each (rho, cp, mu, nu, k, Pr) in SI units, cp in kJ/(kg K)."""
    q = saturated(t=t)
    out = []
    for state in (liquid(q.p, t), vapour(q.p, t)):
        rho = 1 / state.v
        mu, k = viscosity(t + 273.15, rho), conductivity(t + 273.15, rho)
        out.append((rho, state.cp, mu, mu / rho, k, state.cp * 1000 * mu / k))
    return tuple(out)
