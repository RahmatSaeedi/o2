"""Chapter 6: flow in pipes and pumps. The relations of the chapter as functions.

SI units inside: m, s, kg, Pa. Flow V in m3/s unless a name says _h (m3/h).
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, write_output  # noqa: E402
from steam import liquid, p_sat, saturated  # noqa: E402

G = constant("standard_gravity")
PATM = 101.325                       # kPa, standard atmosphere

# IAPWS R12-08, Tables 1 and 2 (critical enhancement left out: 1 outside the critical region)
_H0 = (1.67752, 2.20462, 0.6366564, -0.241605)
_H1 = {(0, 0): 5.20094e-1, (1, 0): 8.50895e-2, (2, 0): -1.08374, (3, 0): -2.89555e-1,
       (0, 1): 2.22531e-1, (1, 1): 9.99115e-1, (2, 1): 1.88797, (3, 1): 1.26613, (5, 1): 1.20573e-1,
       (0, 2): -2.81378e-1, (1, 2): -9.06851e-1, (2, 2): -7.72479e-1, (3, 2): -4.89837e-1,
       (4, 2): -2.57040e-1, (0, 3): 1.61913e-1, (1, 3): 2.57399e-1, (0, 4): -3.25372e-2,
       (3, 4): 6.98452e-2, (4, 5): 8.72102e-3, (3, 6): -4.35673e-3, (5, 6): -5.93264e-4}


def viscosity(T, rho):
    """Viscosity of water or steam (Pa s) at T (K) and density rho (kg/m3)."""
    t, r = T / 647.096, rho / 322.0
    mu0 = 100 * math.sqrt(t) / sum(h / t ** i for i, h in enumerate(_H0))
    s = sum(h * (1 / t - 1) ** i * (r - 1) ** j for (i, j), h in _H1.items())
    return mu0 * math.exp(r * s) * 1e-6


def water(t, p=PATM):
    """rho (kg/m3) and mu (Pa s) of liquid water at t (C) and p (kPa absolute)."""
    rho = 1 / liquid(p, t).v
    return rho, viscosity(t + 273.15, rho)


def area(d):
    return math.pi * d * d / 4


def reynolds(rho, u, d, mu):
    return rho * u * d / mu


# [start: friction]
def friction(re, rel):
    """Darcy friction factor: 64/Re, or Colebrook solved by iteration."""
    if re < 2300:
        return 64 / re
    x = -2 * math.log10(rel / 3.7 + 5.74 / re ** 0.9)      # first guess of 1/sqrt(f)
    for _ in range(30):
        x = -2 * math.log10(rel / 3.7 + 2.51 * x / re)
    return 1 / (x * x)
# [end: friction]


class Line:
    """A water line: length, diameter, roughness (m), sum of L_eq/d, sum of K, lift (m);
    ffac multiplies f, to test its uncertainty."""

    def __init__(self, L, d, eps, leq, K, lift, t=20.0, ffac=1.0):
        self.L, self.d, self.eps, self.leq, self.K, self.lift = L, d, eps, leq, K, lift
        self.rho, self.mu = water(t)
        self.t, self.ffac = t, ffac

    def at(self, vh):
        u = vh / 3600 / area(self.d)
        re = reynolds(self.rho, u, self.d, self.mu)
        f = self.ffac * friction(re, self.eps / self.d)
        vhead = u * u / (2 * G)
        pipe = f * self.L / self.d * vhead
        fit = (f * self.leq + self.K) * vhead
        return dict(u=u, re=re, f=f, vhead=vhead, pipe=pipe, fit=fit, loss=pipe + fit,
                    total=self.lift + pipe + fit)

    def head(self, vh):
        return self.lift + (self.at(vh)["loss"] if vh > 0 else 0.0)


class Pump:
    """Teaching pump: H = H0 - a V^2, eta = eta_m (2x - x^2) with x = V/V_b (V in m3/h).
    n = number in parallel; s = speed / rated speed."""

    def __init__(self, H0=32.0, a=0.10, vb=10.0, eta=0.60, n=1, s=1.0):
        self.H0, self.a, self.vb, self.em, self.n, self.s = H0, a, vb, eta, n, s

    def head(self, vh):
        return self.H0 * self.s ** 2 - self.a * (vh / self.n) ** 2

    def eta(self, vh):
        x = vh / self.n / self.s / self.vb
        return self.em * (2 * x - x * x)

    def npshr(self, vh):
        return 1.5 * self.s ** 2 + 0.02 * (vh / self.n) ** 2


def bisect(fun, lo, hi, n=100):
    flo = fun(lo)
    for _ in range(n):
        mid = (lo + hi) / 2
        if (fun(mid) > 0) == (flo > 0):
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# [start: operating]
def operating(pump, line):
    """Flow (m3/h) at which the head of the pump equals the head the line needs."""
    return bisect(lambda v: pump.head(v) - line.head(v), 1e-3, 60.0)
# [end: operating]


def duty(pump, line):
    v = operating(pump, line)
    h, e = pump.head(v), pump.eta(v)
    hyd = line.rho * G * h * v / 3600
    return dict(V=v, H=h, eta=e, hyd=hyd, shaft=hyd / e, kwh=line.rho * G * h / e / 3.6e6)


def npsha(p_surface, t, height, loss):
    """Available NPSH (m). p_surface kPa absolute; height of the surface above the pump (m)."""
    ps = p_sat(t)
    rho = saturated(t=t).vf ** -1
    return (p_surface - ps) * 1000 / (rho * G) + height - loss


def gas_drop(x):
    """Isothermal long pipe, acceleration left out: true dP/P1 from the liquid formula's x."""
    return 1 - math.sqrt(1 - 2 * x)


def gas_drop_full(x, c):
    """The same with the acceleration of the gas; c = f L/(2 d). None beyond the limit of the flow."""
    a, z = x / c, 1.0
    for _ in range(3000):
        q = 1 - 2 * a * (c - math.log(z))
        if q <= a:                       # rho u^2 would exceed P at the outlet
            return None
        z = math.sqrt(q)
    return 1 - z


def gas_limit(c):
    """x at which rho u^2 = P at the outlet: the largest flow of an isothermal line."""
    return c * bisect(lambda a: 1 - a - 2 * a * (c - math.log(a) / 2), 1e-6, 0.9)


SMALL = dict(L=80.0, d=0.035, eps=0.15e-3, leq=360.0, K=1.5, lift=12.0)
LARGE = dict(SMALL, d=0.052)
