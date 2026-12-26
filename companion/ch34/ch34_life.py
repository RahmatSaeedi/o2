"""Chapter 34: openings, thermal expansion, fatigue, drain, water test, publication of values.

    python companion/ch34/ch34_life.py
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
import ch34_door as do  # noqa: E402
import ch34_vessel as ve  # noqa: E402
import steam  # noqa: E402
from bookdata import constant, publish  # noqa: E402
from ch34_vessel import write_output  # noqa: E402

g, NU, EY = ve.g, ve.NU, ve.EY
ALPHA = constant("thermal_expansion_austenitic_steel")
RHO = g("steel_density")
# ABS guide, table 1 (in air), MPa: A, m up to 1e7 cycles, then C, r
CLASS = {"C": (4.23e13, 3.5, 2.59e17, 5.5), "D": (1.52e12, 3.0, 4.33e15, 5.0), "F": (6.30e11, 3.0, 9.97e14, 5.0),
         "G": (2.50e11, 3.0, 2.14e14, 5.0), "W": (1.60e11, 3.0, 1.02e14, 5.0)}
HOLE, FACTOR = 52.0, 3.0          # mm, hole of the drain nozzle; design factor on life (assumed)
STARTS = 7000                     # cold starts in the life: 350 a year for 20 years (assumed)


# [start: life]
def life(rng, detail, t=22.0):
    """Cycles to failure of a weld class; stress range in MPa, plate thickness t in mm."""
    a, m, c, r = CLASS[detail]
    rng *= max(1.0, t / 22) ** 0.25              # thick plate, ABS guide, eq. 3.1
    n = a / rng ** m
    return n if n <= 1e7 else c / rng ** r


def damage(ranges, detail, t=22.0):
    """Miner's sum: used share of the life; ranges = [(stress range, cycles), ...]."""
    return sum(n / life(s, detail, t) for s, n in ranges)
# [end: life]


def allowed_range(n, detail):
    a, m, c, r = CLASS[detail]
    s = (a / n) ** (1 / m)
    return s if n <= 1e7 else (c / n) ** (1 / r)


def edge_factor(nu=NU):
    """Bending stress / hoop stress at a rigidly held edge: 3/sqrt(3(1-nu^2))."""
    return 3 / math.sqrt(3 * (1 - nu ** 2))


def edge_numerical(p, r, t, length=300.0, n=1500, e=EY, nu=NU):
    """Second route: beam on an elastic foundation, D w'''' + E t w / r^2 = p, clamped at x = 0."""
    dp, k, h = e * t ** 3 / 12 / (1 - nu ** 2), e * t / r ** 2, length / n
    m = n + 1
    # finite differences, five diagonals; ghost point gives w' = 0; far end: free of bending
    import numpy as np
    a, b = np.zeros((m, m)), np.full(m, p * h ** 4 / dp)
    for i in range(m):
        if i == 0:
            a[i, i], b[i] = 1, 0
        elif i >= m - 2:
            a[i, i], b[i] = 1, p / k
        else:
            for off, c in ((-2, 1), (-1, -4), (0, 6 + k * h ** 4 / dp), (1, -4), (2, 1)):
                a[i, abs(i + off)] += c
    w = np.linalg.solve(a, b)
    moment = dp * 2 * (w[1] - w[0]) / h ** 2
    return 6 * moment / t ** 2


def lag_max(ratio=2.0):
    """Largest gap of two walls heated by the same film; time constants 1 : ratio."""
    best = max(range(1, 8000), key=lambda i: math.exp(-i / 1000 / ratio) - math.exp(-i / 1000))
    s = best / 1000
    return s, math.exp(-s / ratio) - math.exp(-s)


def slab_gap(film, t1=4.0, t2=8.0, k=None, rho_c=None, cells=40):
    """Second route with conduction inside the walls: largest gap of the mean temperatures of two
    steel walls (mm) heated on one face by the same film (W/(m2 K)), as a share of the step."""
    import numpy as np
    k = k or 15.0                                 # W/(m K), stainless steel (assumed)
    rho_c = rho_c or RHO * 500.0                  # J/(m3 K)
    tau = rho_c * t1 / 1000 / film + rho_c * (t1 / 1000) ** 2 / k
    dt, state = tau / 400, []
    for t in (t1, t2):
        h = t / 1000 / cells
        a = np.zeros((cells, cells))
        for i in range(cells):
            for j in (i - 1, i + 1):
                if 0 <= j < cells:
                    a[i, j] += k / h ** 2 / rho_c
                    a[i, i] -= k / h ** 2 / rho_c
        g0 = 1 / (1 / film + h / 2 / k) / h / rho_c
        a[0, 0] -= g0
        b = np.zeros(cells)
        b[0] = g0
        state.append([np.linalg.inv(np.eye(cells) - dt * a), b * dt, np.zeros(cells)])
    best = 0.0
    for _ in range(2400):
        for s in state:
            s[2] = s[0] @ (s[2] + s[1])
        best = max(best, state[0][2].mean() - state[1][2].mean())
    return best


def pool_on_slope(ridge, slope, r):
    """Water behind a girth ridge on a sloping floor: length and volume (mm, mm3)."""
    return ridge / slope, 4 / 3 * math.sqrt(2 * r) * ridge ** 2.5 / (2.5 * slope)


def swings():
    """Full cycles in the life, and small swings 10-150-10 kPa: the last pulse runs on into heating."""
    n = g("cycles_design_year_mean") / g("sterilizers_total") * g("working_days_per_year") * g("sterilizer_design_life")
    return n, n * (g("vacuum_pulses") - 1)


def main():
    v = ve.results()
    n1, n2 = swings()
    big, small = ve.P_EXP - ve.P_LOW, g("pulse_high_pressure") / 1000 - ve.P_LOW

    need_in, need_out = HOLE * v["ti"], HOLE * v["te"]
    extra_in, extra_out = HOLE * (v["tc"] - v["ti"]), HOLE * (v["tc"] - v["te"])
    pad = (need_out - extra_out) / 8
    out = ["hole %.0f mm: removed strip for inside pressure %.0f mm2, spare %.0f mm2" % (HOLE, need_in, extra_in),
           "for outside pressure %.0f mm2, spare %.0f mm2, missing %.0f mm2 = 8 mm pad, %.1f mm on each side" % (need_out, extra_out, need_out - extra_out, pad / 2),
           "hole in a cylinder: 3 hoop - axial = 2.5 hoop = %.1f MPa (design), %.1f MPa (swing of one cycle)" % (2.5 * v["hoop"], 2.5 * v["hoop"] * big / ve.P_D)]
    r = v["do"] / 2 - v["tc"] / 2
    s, gap = lag_max()
    ac, aj = math.pi * (ve.D_IN + v["tw"]) * v["tw"], math.pi * (v["dj"] + 4) * 4
    dt = 114 * gap
    slab = [(f, f * .008 / 15, slab_gap(f)) for f in (50, 1000, 5000, 20000)]
    axial = lambda p: p * math.pi * do.D_G ** 2 / 4 / (ac + aj)       # noqa: E731
    free = EY * ALPHA * dt
    out += ["growth of the chamber 20 to 134 C: length %.2f mm, diameter %.2f mm" % (ALPHA * 114 * ve.LENGTH, ALPHA * 114 * ve.D_IN),
            "largest lag: %.4f of the step at %.3f time constants of the jacket: %.1f K" % (gap, s, dt),
            "sections: chamber %.0f, jacket %.0f mm2; share %.4f" % (ac, aj, aj / (ac + aj)),
            "E alpha dT %.1f MPa; chamber +%.1f, jacket -%.1f MPa" % (free, free * aj / (ac + aj), free * ac / (ac + aj)),
            "conduction in the walls: film, Biot (8 mm), gap/step, gap, chamber stress"]
    out += ["  %6.0f W/(m2 K)  %5.2f  %.3f  %.1f K  %.0f MPa" % (f, bi, x, 114 * x, EY * ALPHA * 114 * x * aj / (ac + aj)) for f, bi, x in slab]
    out += ["20 K instead: chamber %.1f, jacket %.1f MPa" % (EY * ALPHA * 20 * aj / (ac + aj), EY * ALPHA * 20 * ac / (ac + aj))]
    write_output(__file__, "i_openings", out)

    hoop = lambda p: p * r / v["tc"]                                  # noqa: E731
    ef = edge_factor()
    edge = lambda p: (ef + 0.5) * hoop(p)                             # noqa: E731
    centre = lambda p: do.door_state(p, 29)[0]                        # noqa: E731
    rim = lambda p: do.overhang_stress(p, 29, do.RIM)                 # noqa: E731
    hole = lambda p: 3 * hoop(p) - axial(p)                           # noqa: E731
    thick = 30 - do.CA                                                # corroded door
    out = ["cycles %.0f; small swings %.0f; together %.0f; ranges %.5f and %.3f MPa" % (n1, n2, n1 + n2, big, small),
           "edge bending / hoop = %.4f; numerical %.4f" % (ef, edge_numerical(1.0, r, v["tc"]) / hoop(1.0)),
           "axial range with the jacket sharing the door force %.1f MPa; free cylinder %.1f" % (axial(big), hoop(big) / 2),
           "thickness factor on the range at 29 mm %.4f, on the life %.3f" % ((29 / 22) ** .25, (29 / 22) ** .75),
           "lambda length sqrt(r t) = %.1f mm" % math.sqrt(r * v["tc"])]
    rows = [("hoop, long seam", hoop, "D"), ("end ring, both sides welded", edge, "F"), ("end ring, one side, root", edge, "W"),
            ("hole edge at a nozzle", hole, "F"), ("door centre, plain plate", centre, "C"),
            ("door centre, attached part", centre, "F"), ("door centre, attached part", centre, "G"),
            ("door centre, bars at 525 mm", rim, "F"), ("door at 0.9 radius, attached", lambda p: centre(p) * (1 - 1.9 / 3.3 * .81), "F")]
    for name, f, cl in rows:
        rng = [(f(big), n1), (f(small), n2)]
        if name.startswith("end ring"):
            rng.append((free * aj / (ac + aj), STARTS))
        th = thick if name.startswith("door") else 8.0
        d = damage(rng, cl, th)
        out.append("%-28s %s  %6.1f and %5.1f MPa  life %.2e  used %.4f x3 = %.3f"
                   % (name, cl, f(big), f(small), life(f(big), cl, th), d, FACTOR * d))
    out.append("allowed range for %.0f cycles x 3: C %.0f, D %.0f, F %.0f, W %.0f MPa" % ((n1,) + tuple(allowed_range(3 * n1, c) for c in "CDFW")))
    out.append("door centre class F, years with factor 3: %.1f" % (20 / (FACTOR * damage([(centre(big), n1), (centre(small), n2)], "F", thick))))
    out.append("six pulses instead of three, class F: x3 = %.3f" % (FACTOR * damage([(centre(big), n1), (centre(small), 5 * n1)], "F", thick)))
    out.append("start and end of a cycle, 10 to 91 kPa, class F: x3 = %.4f" % (FACTOR * damage([(centre(ve.P_ATM - ve.P_LOW), n1)], "F", thick)))
    t = next(x / 10 for x in range(290, 500) if FACTOR * damage([(do.door_state(big, x / 10 - 1)[0], n1), (do.door_state(small, x / 10 - 1)[0], n2)], "F", x / 10 - 1) <= .5)
    out.append("door plate that brings class F to 0.5: %.1f mm" % t)
    write_output(__file__, "j_fatigue", out)

    pt = g("chamber_test_pressure")
    vol = v["volume"]
    water, steel = 1000 * vol, g("chamber_shell_mass") + g("jacket_shell_mass") + 2 * g("door_mass")
    gap_w = 1000 * math.pi / 4 * (v["dj"] ** 2 - 966 ** 2) * ve.LENGTH / 1e9
    e_w = vol * (pt * 1e6) ** 2 / 2 / 2.2e9
    p1, p2 = pt * 1e6 + 101325, 101325
    e_a = p1 * vol / 0.4 * (1 - (p2 / p1) ** (0.4 / 1.4))
    out = ["test pressure %.2f MPa; hoop with 8 mm %.1f MPa; door centre with 30 mm %.1f MPa" % (pt, pt * 479 / 8, do.door_state(pt, 30)[0]),
           "jacket test with the chamber open: %.3f MPa outside over inside; design %.5f" % (pt, v["pe"]),
           "share of the elastic collapse pressure: %.2f" % (pt / v["pcr"]),
           "water %.0f + %.0f kg; steel (shells and doors) %.0f kg; together %.0f kg; per foot of 4: %.1f kN" % (water, gap_w, steel, water + gap_w + steel, (water + gap_w + steel) * 9.80665e-3 / 4),
           "stored energy: water %.0f J; air %.0f kJ; ratio %.0f" % (e_w, e_a / 1000, e_a / e_w),
           "bent doors at the test: 2 x %.0f J; stretched shell %.0f J" % (do.strain_energy(pt, 30) / 1000, (pt * 479 / 8) ** 2 / 2 / EY * g("chamber_shell_mass") / RHO * 1e9 / 1000)]
    ridge = 2.0
    ri = ve.D_IN / 2
    half = math.sqrt(2 * ri * ridge)
    pool = 4 / 3 * half * ridge * ve.LENGTH / 1e6
    exact = (ri ** 2 * math.acos((ri - ridge) / ri) - (ri - ridge) * math.sqrt(2 * ri * ridge - ridge ** 2)) * ve.LENGTH / 1e6
    vapour = steam.saturated(p=g("pulse_low_pressure"))
    out += ["ridge %.0f mm: pool width %.0f mm, %.3f L (exact segment %.3f L)" % (ridge, 2 * half, pool, exact),
            "the same on a floor of 1:100: length %.0f mm, %.4f L, heat %.0f kJ" % (pool_on_slope(ridge, .01, ri)[0], pool_on_slope(ridge, .01, ri)[1] / 1e6, pool_on_slope(ridge, .01, ri)[1] / 1e6 * vapour.hfg),
            "heat to dry it at %.0f kPa: %.0f kJ" % (g("pulse_low_pressure"), pool * vapour.hfg),
            "fall 1:100 over the length: %.1f mm" % (ve.LENGTH / 100)]
    write_output(__file__, "k_release", out)

    with open(os.path.join(ve.DATA, "ch34-fatigue.csv"), "w", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["n", "C", "F", "W", "G"])
        for k in range(0, 41):
            n = 10 ** (4 + k / 10)
            w.writerow(["%.5g" % n] + ["%.5g" % allowed_range(n, c) for c in "CFWG"])
    rec = lambda val, unit, note: dict(value=float("%.5g" % val), unit=unit, note=note, tag="computed", source="companion/ch34", retrieved="2026-12-25")  # noqa: E731
    publish("ch34", {
        "chamber_collapse_pressure_elastic": rec(v["pcr"], "MPa", "elastic collapse pressure of the corroded 7 mm chamber wall, outside over inside"),
        "chamber_edge_stress_range": rec(edge(big), "MPa", "largest surface stress range at the weld of chamber and end ring in one full cycle, rigid ring, bending and axial stress"),
        "door_centre_stress_range": rec(centre(big), "MPa", "bending stress range at the centre of the corroded flat door in one full cycle"),
        "door_bar_share_one_lost": rec(do.bar_shares((0,))[1], "", "force of the neighbour of one lost bar over the equal share; rigid seats on one circle, plate 29 mm without a guide ring"),
        "door_edge_slope_design": rec(do.door_state(ve.P_D, 29)[2], "rad", "slope of the flat door at the gasket circle at the design pressure"),
        "chamber_water_test_mass": rec(water + gap_w + steel, "kg", "shells, two doors and water in chamber and jacket; no frame and no pipes")})


if __name__ == "__main__":
    main()
