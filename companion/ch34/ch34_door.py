"""Chapter 34: flat door, gasket gap, locking bars, residual pressure.

    python companion/ch34/ch34_door.py
Pressures in MPa, lengths in mm, stresses in MPa.
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import ch34_vessel as ve  # noqa: E402
from ch34_vessel import write_output  # noqa: E402

g, NU, S, P_D, EY, CA = ve.g, ve.NU, ve.S, ve.P_D, ve.EY, ve.CA
D_G, C_CODE, BARS = g("door_gasket_diameter"), g("door_plate_factor"), int(g("door_locking_bars"))
A = D_G / 2
RHO = g("steel_density")
P_OP = ve.P_EXP - ve.P_ATM
RIM = 525.0                      # mm, radius where the bars hold the door (disc radius)
CLEAR = 1.0                      # mm, clearance of a bar in its hole (assumed)
BAR_D, ARM = 40.0, 20.0          # mm, bar diameter and free arm (assumed)
SQUEEZE, SET = 2.5, 0.40         # mm squeeze of a passive gasket, share lost by compression set (assumed)


# [start: door]
def stiffness(t, e=EY, nu=NU):
    return e * t ** 3 / (12 * (1 - nu ** 2))


def door_state(p, t, a=A, nu=NU):
    """Simply supported round plate: stress at the centre, deflection, slope of the edge."""
    dp = stiffness(t)
    stress = 3 * (3 + nu) / 8 * p * a * a / t ** 2
    bend = (5 + nu) / (64 * (1 + nu)) * p * a ** 4 / dp
    slope = p * a ** 3 / (8 * (1 + nu) * dp)
    return stress, bend, slope
# [end: door]


def overhang_stress(p, t, b, a=A, nu=NU):
    """Centre stress when the door is held at radius b, outside the gasket circle a."""
    return 1.5 * p * a * a / t ** 2 * ((1 + nu) * math.log(b / a) + 1 - (1 - nu) * a * a / (4 * b * b))


def lever_limit(p, t, s):
    """Largest distance from gasket circle to bars at which the centre stress is s."""
    return ve.bisect(lambda x: overhang_stress(p, t, A + x) - s, 0, 200)


def plate_numerical(p, t, a=A, nu=NU, n=4000, loaded=None):
    """Second route: step the slope equation outwards, then use the condition M(a) = 0.

    `loaded`: radius under pressure, when it is smaller than the support radius a."""
    loaded = loaded or a
    dp, h = stiffness(t), a / n
    # phi'' + phi'/r - phi/r^2 = p r / (2 dp); try phi = c r + particular, both by stepping (u, u')
    def march(load, u1):
        r, u, v = h, u1 * h, u1
        us = [0.0, u]
        for _ in range(n - 1):
            def f(rr, uu, vv):
                return load * min(rr, loaded) ** 2 / rr / (2 * dp) - vv / rr + uu / rr ** 2
            k1 = (v, f(r, u, v))
            k2 = (v + h / 2 * k1[1], f(r + h / 2, u + h / 2 * k1[0], v + h / 2 * k1[1]))
            u, v, r = u + h * k2[0], v + h * k2[1], r + h
            us.append(u)
        return us, v
    up, vp = march(p, 0.0)
    uh, vh = march(0.0, 1.0)
    c = -(vp + nu * up[-1] / a) / (vh + nu * uh[-1] / a)
    phi = [x + c * y for x, y in zip(up, uh)]
    w = sum((phi[k] + phi[k + 1]) / 2 * h for k in range(n))
    moment = dp * (1 + nu) * abs(c)
    return 6 * moment / t ** 2, abs(w), abs(phi[-1])


def wave_between_bars(p, t, a=A, bars=BARS, nu=NU, terms=60, angle=None):
    """Extra edge deflection midway between point supports (biharmonic edge functions)."""
    force = p * math.pi * A * A
    dp, total = stiffness(t), 0.0
    angle = math.pi / bars if angle is None else angle
    for k in range(1, terms + 1):
        n = k * bars
        # w = (x r^n + y r^(n+2)) cos(n angle): no edge moment, given edge force
        m1, m2 = n * (n - 1) * (1 - nu), (n + 2) * (n + 1) + nu * (n + 2 - n * n)
        v1, v2 = (1 - nu) * n * n * (n - 1), (1 - nu) * n * n * (n + 1) - 4 * n * (n + 1)
        x = 1 / (v1 - v2 * m1 / m2)
        y = -x * m1 / m2
        amp = force / (math.pi * a) * a ** 3 / dp * (x + y)
        total += amp * (1 - math.cos(n * angle))
    return abs(total)


def edge_influence(angle, nu=NU, terms=400):
    """Edge deflection of a free round plate at `angle` from an edge force, in units of force a^2/(pi D).

    Only the wavy part (n >= 2): the parts n = 0 and 1 move the plate as a rigid body."""
    return sum((2 * n + 1 + nu) * math.cos(n * angle) / ((1 - nu) * (3 + nu) * n * n * (n * n - 1)) for n in range(2, terms))


def bar_shares(lost=(), bars=BARS, t=29.0, spring=None):
    """Force of each bar over the equal share when the bars in `lost` carry nothing.

    Unknown: bar forces and three rigid motions; conditions: no gap at a working bar, force and two
    moments in balance. `spring`: stiffness of one bar with its seat, N/mm (None = rigid)."""
    import numpy as np
    kept, ang = [i for i in range(bars) if i not in lost], 2 * math.pi / bars
    while True:
        m = len(kept)
        a, b = np.zeros((m + 3, m + 3)), np.zeros(m + 3)
        for r, i in enumerate(kept):
            for c, j in enumerate(kept):
                a[r, c] = edge_influence(ang * (i - j))
            if spring:
                a[r, r] += math.pi * stiffness(t) / A ** 2 / spring
            for c, x in enumerate((1.0, math.cos(ang * i), math.sin(ang * i))):
                a[r, m + c] = a[m + c, r] = x
        b[m] = bars
        force = np.linalg.solve(a, b)[:m]
        if force.min() >= 0:
            break
        kept.pop(int(force.argmin()))             # a bar only pushes: it cannot pull the door
    out = [0.0] * bars
    for i, f in zip(kept, force):
        out[i] = float(f)
    return out


def rim_lift(p, t, b=RIM, a=A, n=4000):
    """Deflection at the gasket circle a when the door rests at radius b (stepping)."""
    loaded, dp, h = a, stiffness(t), b / n
    # moment equation with M(b) = 0: slope = c r + particular; outside a the shear is p a^2/(2 r)
    def particular(r):
        if r <= loaded:
            return -p * r ** 3 / (16 * dp)
        q = p * a * a / 2
        # phi = (1/r) * integral of r * (integral of -shear/D)
        return -(p * a ** 4 / 16 + (p * a * a / 4) * (r * r - a * a) / 2 + q * (r * r / 2 * math.log(r / a) - (r * r - a * a) / 4)) / (dp * r)
    d = (particular(b) - particular(b - h)) / h
    c = -(d + NU * particular(b) / b) / (1 + NU)
    steps = 200
    hh = (b - a) / steps
    return sum((c * r + particular(r)) * hh for r in (a + (k + .5) * hh for k in range(steps)))


def strain_energy(p, t, n=2000):
    """Energy stored in one bent door: half of pressure times the volume swept, N mm."""
    dp, h = stiffness(t), A / n
    vol = sum(2 * math.pi * r * h * p * (A * A - r * r) / (64 * dp) * ((5 + NU) / (1 + NU) * A * A - r * r)
              for r in ((k + .5) * h for k in range(n)))
    return p * vol / 2


def centre_extra(bars, nu=NU, terms=400):
    """Extra centre deflection of point supports, in units of total load x a^2 / plate stiffness."""
    total = 0.0
    for k in range(1, terms + 1):
        n = k * bars
        m1, m2 = n * (n - 1) * (1 - nu), (n + 2) * (n + 1) + nu * (n + 2 - n * n)
        v1, v2 = (1 - nu) * n * n * (n - 1), (1 - nu) * n * n * (n + 1) - 4 * n * (n + 1)
        x = 1 / (v1 - v2 * m1 / m2)
        total += (x - x * m1 / m2) / math.pi
    return abs(total)


def thickness(p, s, c=C_CODE):
    return D_G * math.sqrt(c * p / s) + CA


def bar(force, d=BAR_D, arm=ARM):
    shear = force / (math.pi * d * d / 4)
    bending = 32 * force * arm / (math.pi * d ** 3)
    return shear, bending, math.sqrt(bending ** 2 + 3 * shear ** 2)


def main():
    need = thickness(P_D, S)
    t = 30 - CA
    st, w, th = door_state(P_D, t)
    sn, wn, tn = plate_numerical(P_D, t)
    out = ["door thickness %.3f mm (root %.5f); plate 30 mm; corroded %.0f" % (need, math.sqrt(C_CODE * P_D / S), t),
           "S = 100 MPa: %.2f mm; S = 120: %.2f mm; C = 0.309: %.2f mm" % (thickness(P_D, 100), thickness(P_D, 120), thickness(P_D, S, 3 * 3.3 / 32)),
           "elastic factor at the centre 3(3+nu)/32 = %.4f; mean over a diameter 0.25" % (3 * 3.3 / 32),
           "centre stress %.1f MPa (code form C = 0.30: %.1f); numerical %.1f" % (st, C_CODE * P_D * D_G ** 2 / t ** 2, sn),
           "stiffness %.4e N mm; deflection %.4f mm, numerical %.4f; slope %.6f, numerical %.6f" % (stiffness(t), w, wn, th, tn),
           "at 134 C: gauge %.5f MPa, deflection %.3f mm; vacuum %.5f MPa: %.3f mm" % (P_OP, w * P_OP / P_D, ve.P_ATM - ve.P_LOW, w * (ve.P_ATM - ve.P_LOW) / P_D),
           "held at 525 mm: centre stress %.1f MPa, numerical %.1f; lever for %.0f MPa: %.1f mm" % (
               overhang_stress(P_D, t, RIM), plate_numerical(P_D, t, RIM, loaded=A)[0], S, lever_limit(P_D, t, S)),
           "plate for 115 MPa held at 525 mm: %.2f mm" % (1 + 29 * math.sqrt(overhang_stress(P_D, 29, RIM) / S)),
           "mass of a door %.2f kg; weight %.2f kN; two doors / shell of the chamber %.2f" % (
               RHO * math.pi / 4 * 1.05 ** 2 * .03, RHO * math.pi / 4 * 1.05 ** 2 * .03 * 9.80665e-3,
               2 * g("door_mass") / g("chamber_shell_mass")),
           "thickness for S = 88 MPa: %.2f mm; stress at 27.98 mm (needed thickness, eroded): %.1f MPa" % (thickness(P_D, 88), door_state(P_D, need - CA)[0]),
           "hoop-wise stress over the centre stress at r/a = 0.5, 0.9, 1: %.3f, %.3f, %.3f" % tuple(1 - 1.9 / 3.3 * x * x for x in (.5, .9, 1)),
           "spherical cap, radius 1000 mm: membrane wall %.2f mm (E 0.85)" % (P_D * 1000 / 2 / (S * .85))]
    write_output(__file__, "e_door", out)

    wave = wave_between_bars(P_D, t)
    tilt = th * (RIM - A)
    k = P_OP / P_D
    out = ["edge slope %.5f rad x %.0f mm = %.3f mm" % (th, RIM - A, tilt),
           "wave between %d bars %.4f mm (6 bars %.3f mm); three supports, whole: %.5f P a2/D" % (BARS, wave, wave_between_bars(P_D, t, bars=6), wave_between_bars(P_D, t, bars=3) * stiffness(t) / (P_D * math.pi * A ** 4)),
           "opening at the gasket: clearance %.1f + tilt %.3f + wave %.3f = %.3f mm at design" % (CLEAR, tilt, wave, CLEAR + tilt + wave),
           "door resting at 525 mm, gasket at 500 mm: lift %.3f mm instead of %.3f" % (rim_lift(P_D, t), tilt),
           "first term of the wave: %.4f mm" % (2 * P_D * math.pi * A ** 4 * (2 * BARS + 1.3) / (math.pi * stiffness(t) * .7 * 3.3 * BARS ** 2 * (BARS ** 2 - 1))),
           "at 134 C: %.3f mm" % (CLEAR + k * (tilt + wave)),
           "passive gasket: squeeze %.1f, set %.0f %% leaves %.2f mm; after opening %.2f mm" % (SQUEEZE, 100 * SET, SQUEEZE * (1 - SET), SQUEEZE * (1 - SET) - CLEAR - tilt - wave),
           "door warmer inside by 20 K: slope %.5f, tilt %.3f mm, bow %.2f mm" % (1.6e-5 * 20 * A / 30, 1.6e-5 * 20 * A / 30 * 25, 1.6e-5 * 20 * A ** 2 / 60)]
    write_output(__file__, "f_gasket", out)

    area = math.pi / 4 * D_G ** 2 / 1e6
    f, fo = P_D * area * 1000, P_OP * area * 1000
    fb = f / BARS
    out = ["area %.5f m2; design force %.2f kN = %.1f t; at 134 C %.2f kN" % (area, f, f / 9.80665, fo),
           "per bar %.3f kN" % fb]
    one, three = bar_shares((0,)), bar_shares((11, 0, 1))
    out.append("one bar lost: shares from the lost bar on: " + " ".join("%.2f" % x for x in one[:7]))
    out.append("three side by side lost: " + " ".join("%.2f" % x for x in three[:8]))
    out.append("one lost, bar with seat 5e5, 1e5 N/mm: %.2f, %.2f" % (bar_shares((0,), spring=5e5)[1], bar_shares((0,), spring=1e5)[1]))
    for name, x in (("equal", 1.0), ("one lost, half to each neighbour", 1.5), ("one lost, plate on 11 supports", one[1]),
                    ("the same at 134 C", one[1] * P_OP / P_D), ("three lost, half to each side", 2.5), ("three lost, plate on 9 supports", max(three)),
                    ("only four of twelve carry", 3.0)):
        sh, be, eq = bar(x * fb * 1000)
        out.append("%-34s %6.2f kN: shear %5.1f, bending %5.1f, combined %5.1f MPa" % (name, x * fb, sh, be, eq))
    write_output(__file__, "g_bars", out)

    out = []
    for name, p in (("5 psig (accident)", 5 * ve.PSI), ("2 psi (patent valve)", 2 * ve.PSI), ("5 kPa", .005), ("1 kPa", .001), ("0.1 kPa", .0001)):
        out.append("%-22s %7.3f kPa -> %8.3f kN = %7.0f kg weight" % (name, p * 1000, p * area * 1000, p * area * 1e6 / 9.80665))
    out.append("force 200 N at pressure %.3f kPa" % (200 / area / 1000))
    acc = 5e3 * area / g("door_mass")
    out.append("5 kPa on a free door of %.0f kg: %.1f m/s2; after 0.3 m %.1f m/s (constant pressure, upper bound)" % (g("door_mass"), acc, math.sqrt(2 * acc * .3)))
    write_output(__file__, "h_residual", out)

    with open(os.path.join(ve.DATA, "ch34-door.csv"), "w", newline="\n") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["r", "w"])
        dp = stiffness(t)
        for i in range(-50, 51):
            r = i * 10
            wr.writerow([r, "%.4f" % (P_D * (A * A - r * r) / (64 * dp) * ((5 + NU) / (1 + NU) * A * A - r * r))])


if __name__ == "__main__":
    main()
