"""Chapter 34: loads on the walls, inside pressure, buckling, round against box.

    python companion/ch34/ch34_vessel.py
Pressures in MPa, lengths in mm, stresses in MPa. Project values by name from companion/design.
"""
from __future__ import annotations

import csv
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bookdata  # noqa: E402
from bookdata import constant, read  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
NU = 0.3                                         # Poisson's ratio (assumed)
PSI = 0.006894757                                # MPa
PLATES = (3, 4, 5, 6, 8, 10, 12)                 # commercial plate list (assumed)


def write_output(program, name, lines):
    """bookdata.write_output with long lines folded."""
    bookdata.write_output(program, name, [y for x in lines for y in textwrap.wrap(x, 78, subsequent_indent="    ", drop_whitespace=True, replace_whitespace=False)])


def g(key):
    return read("design", key)


D_IN, LENGTH = g("chamber_inside_diameter"), g("chamber_inside_length")
P_D, S, EFF, CA = g("chamber_design_pressure"), g("chamber_allowable_stress"), g("chamber_joint_efficiency"), g("chamber_corrosion_allowance")
EY, SF = g("chamber_elastic_modulus"), g("chamber_buckling_safety_factor")
P_SEA = constant("standard_atmosphere_pressure") / 1000
P_ATM, P_EXP = g("atmospheric_pressure") / 1000, g("exposure_pressure") / 1000
P_LOW = g("pulse_low_pressure") / 1000


def cases():
    """Pressure inside minus outside of each wall (positive = pushed outwards), MPa."""
    jacket = P_EXP                                # jacket steam at the exposure pressure
    out = {}
    for name, chamber in (("vacuum", P_LOW), ("pulse", g("pulse_high_pressure") / 1000), ("exposure", P_EXP), ("open", P_ATM)):
        out[name] = (chamber - jacket, jacket - P_ATM, chamber - P_ATM)
    return out


# [start: wall]
def wall_inside(p, r, s, eff):
    """Wall of a cylinder under inside pressure: p r / (s eff - 0.6 p)."""
    return p * r / (s * eff - 0.6 * p)


def collapse(t, do, length, e=EY, nu=NU):
    """Elastic collapse pressure of a short cylinder (Windenburg and Trilling)."""
    x = t / do
    return 2.42 * e * x ** 2.5 / ((1 - nu ** 2) ** 0.75 * (length / do - 0.45 * math.sqrt(x)))
# [end: wall]


def collapse_two_terms(t, d, length, e=EY, nu=NU):
    """Second route: bending + stretching for each whole number of lobes; smallest one."""
    k = math.pi * d / (2 * length)
    best = (1e9, 0)
    for n in range(2, 30):
        stretch = 2 * e * (t / d) / (n * n / (k * k) + 1) ** 2
        bend = 2 * e / (3 * (1 - nu ** 2)) * (t / d) ** 3 * (n * n + k * k) ** 2
        best = min(best, ((stretch + bend) / (n * n + k * k / 2), n))
    return best


def collapse_long(t, d, e=EY, nu=NU):
    return 2 * e / (1 - nu ** 2) * (t / d) ** 3


def simple_rule(t, d, length, e=EY, nu=NU):
    """4 pi/(3 sqrt 3) E (t/d)^2.5 (d/L) / (1-nu^2)^0.75: minimum over a continuous lobe number."""
    return 4 * math.pi / (3 * math.sqrt(3)) * e * (t / d) ** 2.5 * d / length / (1 - nu ** 2) ** 0.75


def best_lobes(t, d, length, nu=NU):
    a = 2 * (t / d) * (math.pi * d / (2 * length)) ** 4
    b = 2 * (t / d) ** 3 / (3 * (1 - nu ** 2))
    return (3 * a / b) ** (1 / 8)


def johnson(t, do, length, sy, e=EY):
    """Collapse pressure with yielding: slenderness and J. B. Johnson parabola (kirkland2022)."""
    lam = math.sqrt(math.pi ** 2 * e / (collapse(t, do, length, e) * do / (2 * t)))
    cc = math.sqrt(2 * math.pi ** 2 * e / sy)
    stress = sy * (1 - 0.5 * (lam / cc) ** 2)
    return lam, cc, stress, 2 * t * stress / do


def bisect(f, a, b):
    fa = f(a)
    for _ in range(80):
        m = (a + b) / 2
        if fa * f(m) <= 0:
            b = m
        else:
            a, fa = m, f(m)
    return (a + b) / 2


def outside(t):
    return D_IN + 2 * CA + 2 * t


def wall_outside(p, length=LENGTH, sf=SF):
    return bisect(lambda t: collapse(t, outside(t), length) / sf - p, 0.5, 40)


def next_plate(t, plates=PLATES):
    return next(x for x in plates if x >= t)


def box_plate(p, span, s):
    """Fixed strip: largest moment p b^2/12, stress p b^2/(2 t^2)."""
    return span * math.sqrt(p / (2 * s))


def results():
    r = D_IN / 2 + CA
    ti = wall_inside(P_D, r, S, EFF)
    pe = P_D + P_SEA
    te = wall_outside(pe)
    tw = next_plate(te + CA)
    tc = tw - CA
    dj = D_IN + 2 * tw + 2 * g("jacket_gap")
    tj = wall_inside(P_D, dj / 2 + CA, S, EFF) + CA
    return dict(ti=ti, pe=pe, te=te, need=max(ti, te) + CA, tw=tw, tc=tc, do=outside(tc),
                pcr=collapse(tc, outside(tc), LENGTH), hoop=P_D * (r + tc / 2) / tc, dj=dj, tj=tj,
                volume=math.pi / 4 * D_IN ** 2 * LENGTH / 1e9)


def main():
    v = results()
    out = ["case        chamber wall   jacket wall   door   (inside - outside, MPa)"]
    for k, x in cases().items():
        out.append("%-10s  %9.4f  %11.4f  %9.4f" % ((k,) + x))
    out += ["design: chamber wall outside over inside %.5f MPa = %.1f + %.6f" % (v["pe"], P_D, P_SEA),
            "design pressure / gauge pressure at 134 C: %.3f" % (P_D / (P_EXP - P_ATM)),
            "load diagonal %.2f mm; volume %.5f m3; box 660 mm %.5f m3; ratio %.3f"
            % (600 * math.sqrt(2), v["volume"], .66 ** 2 * LENGTH / 1000, v["volume"] / (.66 ** 2 * LENGTH / 1000)),
            "volume use %.4f; extra volume %.4f m3" % (8 * .054 / v["volume"], v["volume"] - .66 ** 2 * LENGTH / 1000)]
    out.append("same clearance on both: 30 mm %.3f, 50 mm %.3f" % tuple(math.pi / 4 * (600 * math.sqrt(2) + 2 * c) ** 2 / (600 + 2 * c) ** 2 for c in (30, 50)))
    fill = g("steam_fill_mass")
    extra = fill * (1 - .66 ** 2 * LENGTH / 1000 / v["volume"])
    out.append("fill steam %.3f kg a cycle; the extra volume takes %.3f kg = %.1f %% of %.2f kg"
               % (fill, extra, 100 * extra / g("steam_per_cycle"), g("steam_per_cycle")))
    write_output(__file__, "a_loads", out)

    r = D_IN / 2 + CA
    out = ["wall for inside pressure %.4f mm (S %.0f, E %.2f, r %.0f); mean-radius form %.4f" % (v["ti"], S, EFF, r, P_D * r / (S * EFF - .5 * P_D)),
           "S E - 0.6 P = %.2f" % (S * EFF - .6 * P_D),
           "S = 100: %.4f mm; E = 0.70: %.4f mm; E = 1: %.4f mm" % (wall_inside(P_D, r, 100, EFF), wall_inside(P_D, r, S, .7), wall_inside(P_D, r, S, 1)),
           "S = 100 and E = 0.70 together: %.3f mm + 1" % wall_inside(P_D, r, 100, .7),
           "16.7 ksi = %.1f MPa; Rp0.2 150 MPa / 1.5 = %.0f; Rp1.0 180 / 1.5 = %.0f" % (16.7 * PSI * 1000, 150 / 1.5, 180 / 1.5),
           "hoop stress %.3f MPa in %.0f mm (P %.1f); axial %.3f" % (v["hoop"], v["tc"], P_D, v["hoop"] / 2),
           "jacket: inside diameter %.0f mm, wall %.4f mm" % (v["dj"], v["tj"])]
    write_output(__file__, "b_inside", out)

    t, do = v["tc"], v["do"]
    lam, cc, scr, pj = johnson(t, do, LENGTH, 150)
    out = ["allowed outside pressure of the wall for inside pressure (%.3f mm): %.5f MPa" % (v["ti"], collapse(v["ti"], outside(v["ti"]), LENGTH) / SF),
           "collapse of that wall %.4f MPa; long tube 7 mm %.4f MPa" % (collapse(v["ti"], outside(v["ti"]), LENGTH), collapse_long(t, do)),
           "3 mm plate, corroded 2 mm: collapse %.4f MPa" % collapse(2, outside(2), LENGTH),
           "3 mm plate, new: collapse %.4f MPa" % collapse(3, D_IN + 6, LENGTH),
           "wall against buckling %.4f mm; required %.4f; plate %d mm; corroded %.0f; Do %.0f" % (v["te"], v["need"], v["tw"], t, do),
           "t/Do %.6f; ^2.5 %.4e; L/Do %.4f; correction %.4f; lobes %.2f" % (t / do, (t / do) ** 2.5, LENGTH / do, .45 * math.sqrt(t / do), best_lobes(t, do, LENGTH)),
           "collapse 7 mm: %.4f MPa; /3 = %.5f; continuous rule %.4f; ratio to long tube %.1f" % (v["pcr"], v["pcr"] / SF, simple_rule(t, do, LENGTH), v["pcr"] / collapse_long(t, do)),
           "lobe by lobe: %.4f MPa with %d lobes" % collapse_two_terms(t, do, LENGTH),
           "stress at collapse %.1f MPa; slenderness %.1f, limit %.1f; with yielding %.1f MPa -> %.4f MPa, /3 = %.4f" % (v["pcr"] * do / 2 / t, lam, cc, scr, pj, pj / SF),
           "with a yield stress of 131 MPa: %.4f MPa, /3 = %.4f" % (johnson(t, do, LENGTH, 131)[3], johnson(t, do, LENGTH, 131)[3] / SF),
           "two-term sum of the derivation at d = 959, n = 4, 5, 6: %.3f, %.3f, %.3f" % tuple(
               2 * EY * t / 959 * (math.pi * 959 / 2 / LENGTH) ** 4 / n ** 6 + 2 * EY / 3 / .91 * (t / 959) ** 3 * n * n for n in (4, 5, 6)),
           "NASA factor 0.75: %.4f MPa; /3 = %.4f; /1.5 = %.4f; real margin over %.4f: %.2f" % (.75 * v["pcr"], .25 * v["pcr"], .5 * v["pcr"], v["pe"], .75 * v["pcr"] / v["pe"]),
           "E 190 GPa instead of 186: %.4f MPa" % (collapse(t, do, LENGTH, 190000) / SF)]
    for n in (1, 2):
        w = wall_outside(v["pe"], LENGTH / (n + 1))
        out.append("%d stiffening ring(s): wall %.3f mm, with allowance %.3f, plate %d" % (n, w, w + CA, next_plate(w + CA)))
    out.append("twice the length: allowed %.4f MPa; 6 mm plate (5 corroded): %.4f MPa" % (collapse(t, do, 2 * LENGTH) / SF, collapse(5, outside(5), LENGTH) / SF))
    write_output(__file__, "c_buckling", out)

    out = ["flat wall 660 mm, fixed strip, %.4f MPa, stress limit 1.5 S = %.1f: %.2f mm + %.0f" % (v["pe"], 1.5 * S, box_plate(v["pe"], 660, 1.5 * S), CA)]
    for span in (330, 220, 165, 132):
        out.append("  span %d mm: %.2f mm + %.0f" % (span, box_plate(v["pe"], span, 1.5 * S), CA))
    out.append("bending stress of a flat 7 mm wall, 660 mm: %.0f MPa; round wall, inside P: %.1f MPa" % (P_D * 660 ** 2 / 2 / 49, v["hoop"]))
    out.append("ratio flat/round b^2/(2 t r) = %.0f" % (660 ** 2 / 2 / 7 / (D_IN / 2 + CA + 3.5)))
    write_output(__file__, "d_box", out)

    with open(os.path.join(DATA, "ch34-wall.csv"), "w", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["t", "inside", "outside"])
        for k in range(10, 101, 2):
            x = k / 10
            w.writerow([x, "%.5f" % (S * EFF * x / (r + .6 * x)), "%.5f" % (collapse(x, outside(x), LENGTH) / SF)])

    # pressure of the chamber minus pressure of the jacket through one cycle (straight lines, kPa)
    t, rows = 0.0, [(0.0, P_ATM)]
    phases = [("evacuation_time", P_LOW), ("pulse_time", g("pulse_high_pressure") / 1000)] * int(g("vacuum_pulses"))
    phases += [("heating_time", P_EXP), ("exposure_time", P_EXP), ("exhaust_time", P_LOW), ("drying_time", P_LOW), ("air_time", P_ATM)]
    for key, p in phases:
        t += g(key)
        rows.append((t, p))
    with open(os.path.join(DATA, "ch34-cycle.csv"), "w", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["t", "chamber", "door"])
        for a, p in rows:
            w.writerow(["%.1f" % a, "%.1f" % (1000 * (p - P_EXP)), "%.1f" % (1000 * (p - P_ATM))])


if __name__ == "__main__":
    main()
