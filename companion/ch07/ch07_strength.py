"""Chapter 7: stress, thermal expansion, fatigue life, crack growth, gasket ageing, life table.

    python companion/ch07/ch07_strength.py
Small teaching vessel: 304L, inner diameter 500 mm, wall 3 mm, 134 C, 3000 cycles a year.
Stresses in MPa, lengths in mm.
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import steam  # noqa: E402
from bookdata import constant  # noqa: E402
import ch07_corrosion as cor  # noqa: E402

D_IN, WALL, CYCLES, LAG = 500.0, 3.0, 3000.0, 40.0        # mm, mm, 1/year, K (all assumed)
E_MOD = constant("youngs_modulus_austenitic_steel") * 1000
ALPHA = constant("thermal_expansion_austenitic_steel")
P_ATM = 101.325
R = constant("gas_constant")
# ABS guide 2003 (2018), section 3, table 1, in air, MPa: A, m (up to 1e7 cycles)
CLASS = {"C": (4.23e13, 3.5), "D": (1.52e12, 3.0), "E": (1.04e12, 3.0), "F": (6.30e11, 3.0),
         "G": (2.50e11, 3.0), "W": (1.60e11, 3.0)}
ALLOW = 110.0                                             # MPa, ASME value 304L at 200 C (table 9)


def gauge_mpa(t=134.0):
    return (steam.saturated(t=t).p - P_ATM) / 1000


def hoop(p, d=D_IN, t=WALL):
    return p * d / (2 * t)


def cylinder_exact(p, ri, ro, r):
    """Lame: hoop stress of a thick cylinder under inner pressure p."""
    return p * ri ** 2 / (ro ** 2 - ri ** 2) * (1 + ro ** 2 / r ** 2)


def thermal(dt, e=E_MOD, a=ALPHA):
    return e * a * dt


def proof_strength(t, table=((20.0, 200.0), (100.0, 147.0), (200.0, 118.0))):
    """0.2 % proof strength (MPa) at t (C), straight lines between the printed values (outokumpu_grades)."""
    for (t1, s1), (t2, s2) in zip(table, table[1:]):
        if t1 <= t <= t2:
            return s1 + (s2 - s1) * (t - t1) / (t2 - t1)
    raise ValueError(t)


YIELD_316L = ((20.0, 220.0), (100.0, 166.0), (200.0, 137.0))
NU = 0.3


def edge_factor(nu=NU):
    """Axial bending stress at a rigid ring divided by E alpha dT (long thin cylinder, no rotation)."""
    return math.sqrt(3 / (1 - nu ** 2))


def edge_factor_numeric(r=251.5, t=WALL, nu=NU, n=4000):
    """Second route: solve D D4 w + (E t / r^2) w = 0 (D4: fourth derivative) by finite differences, w = 1 and slope 0 at the ring."""
    import numpy as np
    from scipy.sparse import lil_matrix
    from scipy.sparse.linalg import spsolve
    k = 12 * (1 - nu ** 2) / (r * r * t * t)               # fourth derivative + k w = 0
    length = 12 * math.sqrt(r * t)
    h = length / n
    a, b = lil_matrix((n + 1, n + 1)), np.zeros(n + 1)
    a[0, 0], b[0] = 1, 1.0                                 # w = 1
    for i in range(1, n - 1):
        row = {i - 2: 1, i - 1: -4, i: 6 + k * h ** 4, i + 1: -4, i + 2: 1}
        if i == 1:                                         # mirror point: w(-1) = w(1)
            row[1] += row.pop(-1)
        for j, v in row.items():
            a[i, j] = v
    a[n - 1, n - 1] = a[n, n] = 1                          # far end: no displacement
    w = spsolve(a.tocsr(), b)
    curvature = 2 * (w[1] - w[0]) / h ** 2                 # second derivative at 0, with the mirror point
    # stress = E t w2 / (2 (1 - nu^2)); divide by E w0 / r
    return abs(curvature) * t / (2 * (1 - nu ** 2)) * r


def y_edge(q):
    """Shape factor of an edge crack in a plate that is free to bend; q = depth / wall, up to about 0.6
    (usual handbook fit, recalled, no source opened)."""
    return 1.12 - .23 * q + 10.6 * q ** 2 - 21.7 * q ** 3 + 30.4 * q ** 4


def life_share_shape(a1, a2, a0, af, wall=WALL, m=3.0, n=20000):
    """Share of the growth life between a1 and a2 when the shape factor grows with depth."""
    def total(x, y):
        h = (y - x) / n
        return sum(h / (y_edge((x + (k + .5) * h) / wall) * math.sqrt(x + (k + .5) * h)) ** m for k in range(n))
    return total(a1, a2) / total(a0, af)


# [start: fatigue]
def cycles_to_failure(stress_range, detail):
    """N = A / S^m : design curve of a welded detail; stress range in MPa, up to 1e7 cycles."""
    a, m = CLASS[detail]
    return a / stress_range ** m
# [end: fatigue]


def life_share(a1, a2, a0, af, m=3.0):
    """Share of the growth life (a0 to af) that is spent between a1 and a2; Paris law."""
    q = 1 - m / 2
    return (a1 ** q - a2 ** q) / (a0 ** q - af ** q)


def life_share_stepped(a1, a2, a0, af, m=3.0, n=200000):
    """Second route: add da / a^(m/2)."""
    def total(x, y):
        h = (y - x) / n
        return sum(h / (x + (k + .5) * h) ** (m / 2) for k in range(n))
    return total(a1, a2) / total(a0, af)


# [start: ageing]
def life_ratio(ea, t1, t2):
    """Life at t2 divided by life at t1 (C) for an activation energy ea (J/mol)."""
    return math.exp(ea / R * (1 / (t2 + 273.15) - 1 / (t1 + 273.15)))
# [end: ageing]


def life_ratio_two(t1, t2, brk=111.0, high=116e3, low=82e3):
    """Life at t2 / life at t1 for t1 > brk > t2: `high` above the break, `low` below it (gillen2017)."""
    return life_ratio(high, t1, brk) * life_ratio(low, brk, t2)


def main():
    p = gauge_mpa()
    s, th = hoop(p), thermal(LAG)
    out = ["gauge pressure at 134 C: %.4f MPa; hoop %.2f, axial %.2f MPa" % (p, s, s / 2),
           "Lame, inner surface: %.2f MPa; outer: %.2f" % (cylinder_exact(p, 250, 253, 250), cylinder_exact(p, 250, 253, 253)),
           "strain %.2e; growth of the diameter %.4f mm" % (s / E_MOD, s / E_MOD * D_IN),
           "smallest wall for %.0f MPa: %.3f mm; spare %.2f mm" % (ALLOW, p * D_IN / 2 / ALLOW, WALL - p * D_IN / 2 / ALLOW),
           "free growth of 1 m by 114 K: %.2f mm; held: %.0f MPa" % (ALPHA * 1000 * 114, thermal(114)),
           "carbon steel, 1 m, 114 K: %.2f mm" % (constant("thermal_expansion_carbon_steel") * 1000 * 114),
           "lag of 40 K: %.0f MPa; range with pressure %.1f MPa" % (th, th + s),
           "pressure stress is %.1f %% of 200 MPa; range / pressure stress = %.1f" % (s / 2, (th + s) / s),
           "proof strength 304L at 134 C: %.0f MPa; pressure %.1f %% of it, thermal %.0f %%"
           % (proof_strength(134), 100 * s / proof_strength(134), 100 * th / proof_strength(134)),
           "proof strength 316L at 80 C: %.0f MPa" % proof_strength(80, YIELD_316L),
           "rigid ring: factor %.3f (numeric %.3f); axial bending %.0f MPa; hoop share %.1f; hoop at the surface %.0f MPa"
           % (edge_factor(), edge_factor_numeric(), edge_factor() * th, NU * edge_factor() * th, th * (1 + NU * edge_factor()))]
    cor.write_output(__file__, "e_stress", out)

    out = []
    for lag in (40.0, 20.0):
        rng = thermal(lag) + s
        for det, k in (("C", 1), ("D", 1), ("F", 1), ("W", 2)):
            n = cycles_to_failure(rng * k, det)
            out.append("lag %2.0f K, class %s, range %.1f MPa: %.4g cycles = %.2f years" % (lag, det, rng * k, n, n / CYCLES))
    for name, rng in (("bending at a rigid ring", s + th * (1 + NU * edge_factor())), ("reverse 40 K on cooling", 2 * th)):
        out.append("%s: range %.1f MPa, class D %.1f years, class W doubled %.2f years"
                   % (name, rng, cycles_to_failure(rng, "D") / CYCLES, cycles_to_failure(2 * rng, "W") / CYCLES))
    out.append("pressure alone, class D: %.3g cycles by the first branch (beyond 1e7)" % cycles_to_failure(s, "D"))
    out.append("Miner: 3000 at range D(40) + 300 cold starts at %.0f MPa: damage per year %.5f, life %.1f"
               % (thermal(80) + s, 3000 / cycles_to_failure(th + s, "D") + 300 / cycles_to_failure(thermal(80) + s, "D"),
                  1 / (3000 / cycles_to_failure(th + s, "D") + 300 / cycles_to_failure(thermal(80) + s, "D"))))
    sh = life_share(1, 3, .5, 3)
    out.append("share of growth life 0.5-1 mm: %.3f (stepped %.3f); 1-3 mm: %.3f; 2-3 mm: %.3f"
               % (life_share(.5, 1, .5, 3), life_share_stepped(.5, 1, .5, 3), sh, life_share(2, 3, .5, 3)))
    w = cycles_to_failure(2 * (th + s), "W") / CYCLES
    bent = cycles_to_failure(s + th * (1 + NU * edge_factor()), "D") / CYCLES
    for af in (3.0, 1.8):
        out.append("growing shape factor, end at %.1f mm: share left after 1 mm %.3f" % (af, life_share_shape(1, af, .5, af)))
    left = life_share_shape(1, 3, .5, 3)
    out.append("class D seam, time from 1 mm: %.0f years (constant shape, simple range); %.1f years (both severe); half %.1f"
               % (sh * cycles_to_failure(th + s, "D") / CYCLES, left * bent, left * bent / 2))
    cor.write_output(__file__, "f_fatigue", out)

    out = []
    for ea in (116e3, 82e3):
        out.append("Ea %.0f kJ/mol: life(134)/life(121) = %.3f; life(121)/life(150) = %.2f; +10 K at 134: %.3f"
                   % (ea / 1000, life_ratio(ea, 121, 134), life_ratio(ea, 150, 121), life_ratio(ea, 134, 144)))
    out.append("test 1000 h at 150 C: life at 121 C %.0f h (116)" % (1000 * life_ratio(116e3, 150, 121)))
    out.append("life(60)/life(150): %.0f (116 all the way); %.1f x %.1f = %.0f (82 below 111 C); quotient %.1f"
               % (life_ratio(116e3, 150, 60), life_ratio(116e3, 150, 111), life_ratio(82e3, 111, 60),
                  life_ratio_two(150, 60), life_ratio(116e3, 150, 60) / life_ratio_two(150, 60)))
    ar = 8.9e-5 * 1.8
    out.append("EPDM: %.0f e-6 per K; volume growth over 110 K: %.2f %% ; steel groove %.2f %% ; ratio %.1f"
               % (ar * 1e6, 3 * ar * 110 * 100, 3 * ALPHA * 110 * 100, ar / ALPHA))
    out.append("steps of 20.0 C to 134 C on a 500 mm ring: rubber %.2f mm, steel %.2f mm" % (ar * 500 * 110, ALPHA * 500 * 110))
    out.append("membrane: 200 and 1000 ppm h at 0.05 mg/L: %.0f and %.0f h; at 1 mg/L %.0f h" % (200 / .05, 1000 / .05, 200))
    out.append("steel: chromium bound by 0.08 %% C: %.2f %%; by 0.03 %% C: %.2f %%"
               % (.08 * 23 * 52 / (6 * 12.011), .03 * 23 * 52 / (6 * 12.011)))
    cor.write_output(__file__, "g_polymers", out)

    r = cor.rate(cor.I_PASSIVE, cor.equivalent_alloy(), cor.RHO_SS) * 1000 * cor.YEAR
    spare = WALL - p * D_IN / 2 / ALLOW
    out = ["passive loss of %.2f mm: %.0f years" % (spare, spare / r),
           "class D seam: %.0f years; class W seam, half depth: %.1f years"
           % (cycles_to_failure(th + s, "D") / CYCLES, w),
           "active pit through 3 mm: %.1f h" % (cor.pit_time(3e-3) / 3600),
           "SCC through 3 mm: at 30 mm/year %.0f days; at 0.6 mm/year %.0f years" % (3 / 30 * 365.25, 3 / .6),
           "ratio passive/pit: %.1e" % (spare / r * cor.YEAR / cor.pit_time(3e-3)),
           "6 mm wall: range %.1f MPa, class D %.0f years" % (th + hoop(p, t=6), cycles_to_failure(th + hoop(p, t=6), "D") / CYCLES)]
    cor.write_output(__file__, "h_life", out)

    data = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    with open(os.path.join(data, "ch07-fatigue.csv"), "w", newline="\n") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["n", "C", "D", "F", "W"])
        for k in range(0, 41):
            n = 10 ** (3 + k / 10)
            wr.writerow(["%.5g" % n] + ["%.5g" % ((CLASS[c][0] / n) ** (1 / CLASS[c][1])) for c in "CDFW"])
    with open(os.path.join(data, "ch07-pit.csv"), "w", newline="\n") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["h", "x"])
        for k in range(0, 61):
            wr.writerow(["%.3f" % k, "%.5f" % (cor.pit_depth(k * 3600) * 1000)])
    with open(os.path.join(data, "ch07-puddle.csv"), "w", newline="\n") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["k", "f0", "f1", "f10"])
        for k in range(1, 101):
            wr.writerow([k] + ["%.2f" % cor.puddle(20, f, k) for f in (0, .01, .1)])


if __name__ == "__main__":
    main()
