"""Chapter 37, relations of the steam pipe: wall, expansion, flexible leg, supports, purge, flushing, test.

Units: mm, N, MPa for the pipe; K for temperature differences; Pa, m, kg, s for fluids.
"""
from __future__ import annotations

import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # small matrices; the computer is shared
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import constant, read, write_output  # noqa: E402,F401
from steam import liquid, saturated, t_sat  # noqa: E402,F401

G = constant("standard_gravity")
E_COLD = constant("youngs_modulus_austenitic_steel") * 1000      # MPa
ALPHA = constant("thermal_expansion_austenitic_steel")           # 1/K
PIPES = {"DN15": (21.3, 2.11), "DN20": (26.7, 2.11), "DN25": (33.4, 2.77)}   # 10S, wermacpipes
KSI = 6.894757


class Section:
    def __init__(self, od, wall):
        self.od, self.wall, self.di = od, wall, od - 2 * wall
        self.area = math.pi / 4 * (od ** 2 - self.di ** 2)               # mm2
        self.inertia = math.pi / 64 * (od ** 4 - self.di ** 4)           # mm4
        self.modulus = self.inertia / (od / 2)                           # mm3
        self.bore = math.pi / 4 * self.di ** 2                           # mm2


DN20 = Section(*PIPES["DN20"])


def wall_thickness(p, od, s, e=1.0, y=0.4):
    """t = P D / 2(S E + P y), mm; P and S in MPa."""
    return p * od / (2 * (s * e + p * y))


def allowable(t):
    """316L pipe, MPa: straight line between 149 and 260 C (table A-1B of 2008, read in a public leaflet)."""
    s = 16.7 if t <= 148.9 else 16.7 + (14.4 - 16.7) * (t - 148.9) / (260 - 148.9)
    return s * KSI


def growth(length, dt, alpha=ALPHA):
    return alpha * length * dt


def buckling_rise(sec, span, alpha=ALPHA):
    """Temperature rise at which a pipe held at both ends bows between guides `span` apart (Euler, hinged)."""
    return math.pi ** 2 * sec.inertia / (alpha * sec.area * span ** 2)


def leg_length(e, od, move, s):
    """Free length of a guided cantilever that takes `move` with bending stress s."""
    return math.sqrt(3 * e * od * move / s)


def leg_stress(e, od, move, leg):
    return 3 * e * od * move / leg ** 2


def leg_force(e, sec, move, leg):
    return 12 * e * sec.inertia * move / leg ** 3


def code_number(od, move, length, straight):
    """D y / (L - U)^2 with D, y in mm and L, U in m; the simple rule asks for at most 208.3."""
    return od * move / (length - straight) ** 2


def frame(points, sec, e, dt, supports, n_per_m=4):
    """Plane frame of beam elements (second route). points: corners in mm. supports: list of
    (leg number, distance from its start in mm, "x" | "y" | "xy" | "fix").
    dt: one temperature rise, or one for each leg (warm-up: the first run is hot before the second).
    Returns node positions, moments at element ends and the forces of the supports."""
    nodes, elements, where, rise = [np.array(points[0], float)], [], [], []
    dts = [dt] * (len(points) - 1) if np.isscalar(dt) else list(dt)
    for a, b in zip(points, points[1:]):
        a, b = np.array(a, float), np.array(b, float)
        length = np.linalg.norm(b - a)
        marks = {0.0, length} | {d for leg, d, _ in supports if leg == len(where)}
        n = max(2, int(length / 1000 * n_per_m))
        marks |= {length * i / n for i in range(1, n)
                  if all(abs(length * i / n - m) > 5 for m in list(marks))}
        first = len(nodes) - 1
        here = {0.0: first}
        for d in sorted(marks)[1:]:
            nodes.append(a + (b - a) * d / length)
            elements.append((len(nodes) - 2, len(nodes) - 1))
            rise.append(dts[len(where)])
            here[d] = len(nodes) - 1
        where.append(here)
    size = 3 * len(nodes)
    k, f = np.zeros((size, size)), np.zeros(size)
    data = []
    for (i, j), warm in zip(elements, rise):
        d = nodes[j] - nodes[i]
        el = np.linalg.norm(d)
        c, s = d / el
        ea, ei = e * sec.area / el, e * sec.inertia
        a, b, g, h = 12 * ei / el ** 3, 6 * ei / el ** 2, 4 * ei / el, 2 * ei / el
        kl = np.array([[ea, 0, 0, -ea, 0, 0], [0, a, b, 0, -a, b], [0, b, g, 0, -b, h],
                       [-ea, 0, 0, ea, 0, 0], [0, -a, -b, 0, a, -b], [0, b, h, 0, -b, g]])
        r = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        t = np.block([[r, np.zeros((3, 3))], [np.zeros((3, 3)), r]])
        th = e * sec.area * ALPHA * warm * np.array([-1, 0, 0, 1, 0, 0])
        ix = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
        k[np.ix_(ix, ix)] += t.T @ kl @ t
        f[ix] += t.T @ th
        data.append((ix, kl, t, th))
    fixed = {}
    for leg, d, kind in supports:
        n = where[leg][d]
        for dof, name in ((0, "x"), (1, "y"), (2, "r")):
            if kind == "fix" or name in kind:
                fixed[3 * n + dof] = (leg, d, name)
    free = [q for q in range(size) if q not in fixed]
    u = np.zeros(size)
    u[free] = np.linalg.solve(k[np.ix_(free, free)], f[free])
    react = k @ u - f
    moments = [t_[2] for ix, kl, t, th in data for t_ in [kl @ (t @ u[ix]) - th]] + \
              [t_[5] for ix, kl, t, th in data for t_ in [kl @ (t @ u[ix]) - th]]
    return nodes, u, max(abs(m) for m in moments), {v: react[q] for q, v in fixed.items()}


def line_model(runs, clamp, last_guide, dt, sec=DN20, e=E_COLD, step=2100.0):
    """The project's main: anchor, first run, leg, second run, anchor (lengths in mm, chapter 25).
    clamp: distance of a side clamp on the leg from the first corner, or None. Guides of both runs
    begin last_guide before the corner. Returns stress, force on the clamp, reactions, moves, nodes."""
    one, leg, two = runs
    sup = [(0, 0.0, "fix"), (2, float(two), "fix")]
    if clamp is not None:
        sup.append((1, float(clamp), "x"))
    d = last_guide
    while d < max(one, two) - 500:
        if d < one - 500:
            sup.append((0, float(one - d), "y"))
        if d < two - 500:
            sup.append((2, float(d), "y"))
        d += step
    nodes, u, m, react = frame([(0, 0), (one, 0), (one, leg), (one + two, leg)], sec, e, dt, sup)
    force = abs(react[(1, float(clamp), "x")]) if clamp is not None else 0.0
    return m / sec.modulus, force, react, u, nodes


def still_point(first, second):
    """Fraction s of the leg, from the first corner, that does not move sideways: 3 s^2 - 2 s^3 = first/(first+second)."""
    a, b, want = 0.0, 1.0, first / (first + second)
    for _ in range(60):
        c = (a + b) / 2
        a, b = (c, b) if 3 * c ** 2 - 2 * c ** 3 < want else (a, c)
    return (a + b) / 2


def weight(sec, insulation=40.0, rho_ins=100.0, cladding=0.6, water=False, steel=7980.0):
    """N/m of pipe, insulation, aluminium cladding, and water when the line is full."""
    do = sec.od + 2 * insulation
    parts = {"steel": sec.area * 1e-6 * steel * G,
             "insulation": math.pi / 4 * (do ** 2 - sec.od ** 2) * 1e-6 * rho_ins * G if insulation else 0.0,
             "cladding": math.pi * do * cladding * 1e-6 * 2700 * G if insulation else 0.0,
             "water": sec.bore * 1e-6 * 998 * G if water else 0.0}
    return parts


def sag_slope(w, span, e, inertia, kind):
    """Largest slope of the sagging pipe: 'single' span w L^3/24EI, 'clamped' (long run) w L^3/(72 sqrt3 EI)."""
    return w * span ** 3 / (e * inertia) / (24 if kind == "single" else 72 * math.sqrt(3))


def sag(w, span, e, inertia, kind):
    return w * span ** 4 / (e * inertia) / (76.8 if kind == "single" else 384)


def four_span_moment():
    """Largest bending moment of a beam over four equal spans, as a fraction of w L^2 (three-moment equations)."""
    m = np.linalg.solve([[4.0, 1, 0], [1, 4, 1], [0, 1, 4]], [0.5, 0.5, 0.5])      # supports 2, 3, 4
    return float(max(m))


def elbow_factor(sec, radius):
    """Stress factor of a smooth bend, 0.9 / h^(2/3) with h = t R / r^2. RECALLED, not checked in a source."""
    mean = (sec.od - sec.wall) / 2
    return max(1.0, 0.9 / (sec.wall * radius / mean ** 2) ** (2 / 3))


def purge_volumes(c0, target, supply=0.0):
    """Gas changes needed when argon mixes with all the gas in the pipe."""
    return math.log((c0 - supply) / (target - supply))


def miss_probability(total, bad, sample):
    """Chance that a random sample holds none of the bad welds."""
    return math.comb(total - bad, sample) / math.comb(total, sample)


def gas_energy(p1, p2, volume, gamma=1.4):
    """Work (J) that a gas at p1 does when it expands without heat to p2; Pa absolute, m3."""
    return p1 * volume / (gamma - 1) * (1 - (p2 / p1) ** ((gamma - 1) / gamma))


def water_state(t, p=1000.0):
    """Compressibility (1/Pa) and expansion coefficient (1/K) of water from IF97 by differences."""
    v = liquid(p, t).v
    kappa = -(liquid(p + 200, t).v - liquid(p - 200, t).v) / (400e3 * v)
    beta = (liquid(p, t + 0.5).v - liquid(p, t - 0.5).v) / v
    return kappa, beta


def pipe_compliance(sec, e=E_COLD, nu=0.3):
    """Relative volume growth of a closed thin pipe per Pa: d/(E t) (5/4 - nu)."""
    mean = sec.od - sec.wall
    return mean / (e * 1e6 * sec.wall) * (1.25 - nu)
