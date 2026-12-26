"""Chapter 14: the film model of concentration polarisation, by two roads.

    python companion/ch14/ch14_film.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from ch14_balance import save  # noqa: E402
from ch06.ch06_flow import water  # noqa: E402  (IAPWS viscosity)

DIFF = 1.6e-9      # m2/s, NaCl in water near 25 C (recalled, assumed)
DIFF_SI = 1.1e-9    # m2/s, H4SiO4 at 25 C (phreeqc.dat)
NU = 0.893e-6      # m2/s, water at 25 C (recalled, assumed)
DH = 1.0e-3        # m, hydraulic diameter of a spacer channel (assumed)
AREA, LENGTH, GAP, VOID = 37.0, 1.0, 0.71e-3, 0.89   # element: data sheet; void fraction assumed


def beta(Jw, k):
    """c_m/c_b of a fully rejected solute; Jw and k in the same unit."""
    return math.exp(Jw / k)


def beta_real(Jw, k, R):
    """c_m/c_b when the membrane rejects R = 1 - c_p/c_m of the salt at its surface."""
    e = math.exp(Jw / k)
    return e / (R + (1 - R) * e)


def beta_numeric(Jw, k, R, n=20000):
    """Second route: integrate D dc/dx = Jw (c - c_p) outwards from the membrane."""
    c, cp, dx = 1.0, 1 - R, 1 / n          # c_m = 1; x in film thicknesses
    for _ in range(n):
        mid = c - .5 * dx * Jw / k * (c - cp)
        c -= dx * Jw / k * (mid - cp)
    return 1 / c


def velocity(q):
    """Water velocity (m/s) in the feed channels of one element at q (m3/h)."""
    width = AREA / 2 / LENGTH              # each channel serves two membrane sheets
    return q / 3600 / (width * GAP * VOID)


def k_schock(u, dh=DH, nu=NU, diff=DIFF):
    """Mass transfer coefficient (m/s) from Sh = 0.065 Re^0.875 Sc^0.25."""
    re, sc = u * dh / nu, nu / diff
    return 0.065 * re ** .875 * sc ** .25 * diff / dh, re, sc


def diffusivity(D25, T):
    """Stokes-Einstein scaling: D grows as absolute temperature over viscosity."""
    return D25 * (T + 273.15) / 298.15 * water(25)[1] / water(T)[1]


def beta_film(q, J, T, D25=DIFF_SI):
    """Film-model factor at mean channel flow q (m3/h) and flux J (L/(m2 h)), at temperature T."""
    rho, mu = water(T)
    D = diffusivity(D25, T)
    k, re, sc = k_schock(velocity(q), nu=mu / rho, diff=D)
    return math.exp(J / (k * 3.6e6)), dict(nu=mu / rho, D=D, u=velocity(q), Re=re, Sc=sc, k=k * 3.6e6)


def beta_maker(y):
    """Manufacturer's fit for its 8-inch elements."""
    return math.exp(0.7 * y)


def main():
    rows = ["mean flow, flux, u, Re, Sc, Sh, k, film thickness, beta film, y, beta maker"]
    for q, J in ((7.5, 20.), (5.0, 16.)):
        u = velocity(q)
        k, re, sc = k_schock(u)
        y = J * AREA / 1000 / (q + J * AREA / 2000)
        rows.append(f"{q:4.1f} {J:5.1f} {u:6.3f} {re:6.1f} {sc:5.0f} {k * DH / DIFF:5.1f} {k * 3.6e6:6.1f} L/m2h"
                    f" {DIFF / k * 1e6:5.1f} um {beta(J, k * 3.6e6):6.3f} {y:6.3f} {beta_maker(y):6.3f}")
    for dh in (.7e-3, 1e-3, 1.4e-3):
        k = k_schock(velocity(5.0), dh)[0] * 3.6e6
        rows.append(f"d_h {dh * 1e3:.1f} mm: k {k:.1f} L/(m2 h), beta at 16 {beta(16, k):.3f}")
    rows += ["", "Jw/k    beta   beta for R=0.99   numeric"]
    rows += [f"{x:4.2f} {beta(x, 1):7.3f} {beta_real(x, 1, .99):9.3f} {beta_numeric(x, 1, .99):9.3f}"
             for x in (0, .05, .1, .2, .5, 1)]
    rows += ["", "y      exp(0.7 y)"] + [f"{y:4.2f} {beta_maker(y):8.4f}" for y in (.05, .1, .12, .15, .19, .3)]
    rows += ["", "last element of the 75 % case (flow 4.22 m3/h, flux 12.2), film model at the real temperature"]
    for name, D25 in (("NaCl", DIFF), ("silica", DIFF_SI)):
        for T, q, J in ((15, 4.22, 12.2), (25, 4.18, 10.1)):
            b, d = beta_film(q, J, T, D25)
            rows.append(f"{name} {T} C: nu {d['nu']:.3e}, D {d['D']:.2e}, Re {d['Re']:.1f}, Sc {d['Sc']:.0f}, k {d['k']:.1f} L/(m2 h), beta {b:.3f}")
    save(__file__, "film", rows)


if __name__ == "__main__":
    main()
