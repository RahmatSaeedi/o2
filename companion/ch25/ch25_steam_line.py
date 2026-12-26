"""Chapter 25: steam in pipes and valves. The relations of the chapter as functions.

Pressure in kPa absolute, temperature in C, flow in kg/h, diameter in m, unless a name says
otherwise. Properties: companion/steam (IAPWS-IF97). Viscosity: IAPWS R12-08.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read  # noqa: E402
from steam import saturated, throttle, wet  # noqa: E402

# DN: (outside diameter, wall) mm, schedule 10S, from the opened table (wiki_nps)
PIPES = {"DN15": (21.34, 2.11), "DN20": (26.67, 2.11), "DN25": (33.40, 2.77), "DN32": (42.16, 2.77),
         "DN40": (48.26, 2.77), "DN50": (60.33, 2.77)}
# inside diameters that the project uses (companion/design), mm
INSIDE = {"DN15": 17.1, "DN20": 22.5, "DN25": 27.9, "DN32": 36.7, "DN40": 42.8, "DN50": 54.8}
ROUGH = 4.5e-5                      # m, commercial steel (ch06 table; recalled for stainless)

# IAPWS R12-08, tables 1 and 2, critical enhancement left out
_H0 = (1.67752, 2.20462, 0.6366564, -0.241605)
_H1 = {(0, 0): 5.20094e-1, (1, 0): 8.50895e-2, (2, 0): -1.08374, (3, 0): -2.89555e-1,
       (0, 1): 2.22531e-1, (1, 1): 9.99115e-1, (2, 1): 1.88797, (3, 1): 1.26613, (5, 1): 1.20573e-1,
       (0, 2): -2.81378e-1, (1, 2): -9.06851e-1, (2, 2): -7.72479e-1, (3, 2): -4.89837e-1,
       (4, 2): -2.57040e-1, (0, 3): 1.61913e-1, (1, 3): 2.57399e-1, (0, 4): -3.25372e-2,
       (3, 4): 6.98452e-2, (4, 5): 8.72102e-3, (3, 6): -4.35673e-3, (5, 6): -5.93264e-4}


def viscosity(t, rho):
    """Pa s, at t (C) and rho (kg/m3)."""
    tr, r = (t + 273.15) / 647.096, rho / 322.0
    mu0 = 100 * math.sqrt(tr) / sum(h / tr ** i for i, h in enumerate(_H0))
    s = sum(h * (1 / tr - 1) ** i * (r - 1) ** j for (i, j), h in _H1.items())
    return mu0 * math.exp(r * s) * 1e-6


def area(d):
    return math.pi * d * d / 4


def flux(flow, d):
    """Mass flow per area G, kg/(m2 s)."""
    return flow / 3600 / area(d)


def friction(re, rel):
    """Darcy factor, Swamee and Jain (laminar below 2300)."""
    return 64 / re if re < 2300 else 0.25 / math.log10(rel / 3.7 + 5.74 / re ** 0.9) ** 2


def pipe_state(flow, d, p):
    """Velocity (m/s), Re and f of dry saturated steam at pressure p."""
    s = saturated(p=p)
    g = flux(flow, d)
    re = g * d / viscosity(s.t, 1 / s.vg)
    return g * s.vg, re, friction(re, ROUGH / d)


def darcy_drop(flow, d, length, p1):
    """kPa, liquid formula with the density at the start."""
    g = flux(flow, d)
    return pipe_state(flow, d, p1)[2] * length / d * g * g * saturated(p=p1).vg / 2 / 1000


# [start: outlet]
def outlet(flow, d, length, p1):
    """Pressure at the end of a steam pipe (kPa), or None when the flow cannot pass.

    P1^2 - P2^2 = 2 B G^2 (f L / 2d + ln(P1/P2)),  B = P1 v1
    """
    G, B = flux(flow, d), p1 * 1000 * saturated(p=p1).vg
    F = pipe_state(flow, d, p1)[2] * length / (2 * d)
    P1, P2 = p1 * 1000, p1 * 1000
    for _ in range(200):
        square = P1 ** 2 - 2 * B * G * G * (F + math.log(P1 / P2))
        if square <= B * G * G:              # speed would pass the limit sqrt(B)
            return None
        P2 = math.sqrt(square)
    return P2 / 1000
# [end: outlet]


def outlet_steps(flow, d, length, p1, chi=1.0, loss=0.0, n=2000):
    """The same by small steps with steam tables: momentum with real v, energy with heat loss
    (W/m); returns P2 and the dryness at the end (water moves with the steam)."""
    G, m = flux(flow, d), flow / 3600
    f = pipe_state(flow, d, p1)[2]
    s = saturated(p=p1)
    h = s.hf + chi * s.hfg
    v = s.vf + chi * (s.vg - s.vf)
    H = h + (G * v) ** 2 / 2000              # kJ/kg with kinetic energy
    p, dx = p1, length / n

    def state(p, H):
        s = saturated(p=p)
        x = (H - s.hf) / s.hfg
        for _ in range(3):
            v = s.vf + x * (s.vg - s.vf)
            x = (H - (G * v) ** 2 / 2000 - s.hf) / s.hfg
        return s.vf + x * (s.vg - s.vf), x

    v, x = state(p, H)
    for _ in range(n):
        H -= loss * dx / m / 1000
        guess = p - f / d * G * G * v / 2 * dx / 1000
        v2, x2 = state(guess, H)
        p -= (f / d * G * G * (v + v2) / 4 * dx + G * G * (v2 - v)) / 1000
        v, x = state(p, H)
    return p, x


def most(d, length, p1):
    """Largest flow the pipe can pass (kg/h) into a very low pressure, and the end pressure."""
    lo, hi = 1.0, 1e5
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if outlet(mid, d, length, p1) else (lo, mid)
    B = p1 * 1000 * saturated(p=p1).vg
    return lo, flux(lo, d) * math.sqrt(B) / 1000


def most_steps(d, length, p1, n=400):
    """The largest flow again, without P v = const: steam tables, constant total enthalpy, no heat loss.

    For a given G the length used up between p1 and p is the integral of (2 d / f G^2)(-dP/v - G^2 dv/v);
    it has a maximum at the choking pressure. The flow is the G whose greatest length is the pipe.
    """
    s1 = saturated(p=p1)
    ps = [p1 * (0.10 + 0.90 * (1 - i / n)) for i in range(n + 1)]

    def volume(p, G, H):
        s, x = saturated(p=p), 1.0
        for _ in range(4):
            v = s.vf + x * (s.vg - s.vf)
            x = (H - (G * v) ** 2 / 2000 - s.hf) / s.hfg
        return s.vf + x * (s.vg - s.vf)

    def longest(flow):
        G = flux(flow, d)
        f, H = pipe_state(flow, d, p1)[2], s1.hg + (G * s1.vg) ** 2 / 2000
        total = best = 0.0
        v = volume(p1, G, H)
        for a, b in zip(ps, ps[1:]):
            w = volume(b, G, H)
            total += 2 * d / (f * G * G) * ((a - b) * 2000 / (v + w) - G * G * math.log(w / v))
            best, v = max(best, total), w
        return best

    lo, hi = 1.0, 1e4
    for _ in range(40):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if longest(mid) > length else (lo, mid)
    return lo


# ---- valve and orifice ------------------------------------------------------------------
def exponent(p1, chi=1.0, ratio=0.6):
    """n of P v^n = const that joins two points of the isentrope of wet steam."""
    a = _isentrope(p1, chi, p1 * ratio)
    b = wet(p1, chi) if chi < 1 else None
    v1 = b.v if b else saturated(p=p1).vg
    return math.log(1 / ratio) / math.log(a[1] / v1)


def _isentrope(p1, chi, p2):
    """(speed m/s, v) after ideal expansion from rest at p1 to p2, in equilibrium."""
    s1, s2 = saturated(p=p1), saturated(p=p2)
    h1, e = s1.hf + chi * s1.hfg, s1.sf + chi * (s1.sg - s1.sf)
    x = (e - s2.sf) / (s2.sg - s2.sf)
    h2, v2 = s2.hf + x * s2.hfg, s2.vf + x * (s2.vg - s2.vf)
    return math.sqrt(max(0.0, 2000 * (h1 - h2))), v2


def critical_ratio(n):
    return (2 / (n + 1)) ** (n / (n - 1))


def nozzle(p1, p2, chi=1.0):
    """Flow per area kg/(m2 s) of an ideal nozzle, from the steam tables."""
    def g(r):
        u, v = _isentrope(p1, chi, p1 * r)
        return u / v
    r = p2 / p1
    lo, hi = 0.45, 0.75                        # where the maximum lies: golden section
    for _ in range(60):
        a, b = hi - 0.618034 * (hi - lo), lo + 0.618034 * (hi - lo)
        lo, hi = (a, hi) if g(a) < g(b) else (lo, b)
    top = (lo + hi) / 2
    return g(max(r, top)), top


def nozzle_power(p1, v1, r, n):
    """The same from P v^n = const (kPa, m3/kg)."""
    r = max(r, critical_ratio(n))
    return math.sqrt(2 * n / (n - 1) * p1 * 1000 / v1 * (r ** (2 / n) - r ** ((n + 1) / n)))


# ---- heat loss --------------------------------------------------------------------------
def heat_loss(do, ins, t, room, k, h):
    """W/m of a pipe, outside diameter do (m), insulation thickness ins (m)."""
    r1, r2 = do / 2, do / 2 + ins
    return 2 * math.pi * (t - room) / (math.log(r2 / r1) / k + 1 / (h * r2))


def pipe_mass(dn):
    do, w = PIPES[dn]
    return read("design", "steel_density") * math.pi * (do - w) * w * 1e-6      # kg/m


def pipe_inertia(dn):
    do, w = PIPES[dn]
    return math.pi / 64 * (do ** 4 - (do - 2 * w) ** 4) * 1e-12                  # m4


def after_valve(p1, chi, p2):
    return throttle(p1, p2, chi1=chi)
