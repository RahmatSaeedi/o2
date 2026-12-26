"""Chapter 5, steady heat flow: plane walls, networks, cylinders, free convection, radiation.

    python companion/ch05/ch05_steady.py
"""
from __future__ import annotations

import csv
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, write_output  # noqa: E402

K0 = 273.15
SIGMA = constant("stefan_boltzmann_constant")
G = constant("standard_gravity")
KS = constant("stainless_304_conductivity")
CSV = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(fh)]


def interp(table, x, column, key="T"):
    for a, b in zip(table, table[1:]):
        if a[key] <= x <= b[key]:
            return a[column] + (b[column] - a[column]) * (x - a[key]) / (b[key] - a[key])
    raise ValueError(f"{x} is outside the table")


AIR, WATER = rows("ch05_air.csv"), rows("ch05_water.csv")


WOOL = [constant(f"stone_wool_conductivity_{n}C") for n in (50, 100, 150)]


def wool(t):
    """Conductivity of stone wool at mean temperature t (C): straight lines between data."""
    a, b, c = WOOL
    return a + (b - a) * (t - 50) / 50 if t <= 100 else b + (c - b) * (t - 100) / 50


# [start: outside]
def free_convection(ts, ta, d, pressure=101.325):
    """Coefficient (W/m2K) of a horizontal cylinder in still air, ts and ta in C."""
    tf = (ts + ta) / 2 + K0
    rho = interp(AIR, tf, "rho") * pressure / 101.325
    mu, k, pr = (interp(AIR, tf, c) for c in ("mu", "k", "Pr"))
    ra = G / tf * abs(ts - ta) * d**3 * pr / (mu / rho) ** 2
    nu = 0.36 + 0.518 * ra**0.25 / (1 + (0.559 / pr) ** (9 / 16)) ** (4 / 9)
    return nu * k / d, ra


def radiation(ts, ta, emittance):
    """Radiation coefficient (W/m2K) to large surroundings at ta."""
    a, b = ts + K0, ta + K0
    return emittance * SIGMA * (a + b) * (a * a + b * b)
# [end: outside]


def outside(ts, ta, d, emittance, pressure=101.325):
    return free_convection(ts, ta, d, pressure)[0] + radiation(ts, ta, emittance)


# [start: pipe]
def pipe_loss(t_in, ta, r_steel, thickness, emittance, k=None):
    """Loss per metre (W/m) of a pipe of outer radius r_steel at t_in under insulation."""
    ro = r_steel + thickness
    lo, hi = ta, t_in
    for _ in range(80):                       # bisection on the outer temperature
        ts = (lo + hi) / 2
        out = 2 * math.pi * ro * outside(ts, ta, 2 * ro, emittance) * (ts - ta)
        kk = wool((t_in + ts) / 2) if k is None else k
        through = (2 * math.pi * kk * (t_in - ts) / math.log(ro / r_steel)
                   if thickness > 0 else math.inf)
        lo, hi = (ts, hi) if through > out else (lo, ts)
    return out, ts
# [end: pipe]


def series(resistances):
    return sum(resistances)


def main():
    out = []
    # a: two layers, surfaces known: 134 C inside, 30 C outside
    ls, li = 0.006, 0.050
    ki = wool((134 + 30) / 2)
    rs, ri = ls / KS, li / ki
    q = 104 / (rs + ri)
    out += ["[a] steel 6 mm and stone wool 50 mm, surfaces at 134 and 30 C",
            f"k wool at 82 C = {ki:.5f}; R steel = {rs:.3e}, R wool = {ri:.4f} m2K/W",
            f"q = {q:.2f} W/m2; drop in steel {q * rs:.4f} K, in wool {q * ri:.3f} K",
            f"contact: 1/hc = {1 / constant('stainless_contact_conductance'):.2e} m2K/W ="
            f" steel of {1000 * KS / constant('stainless_contact_conductance'):.1f} mm",
            f"air gap 0.5 mm (k = 0.030): {0.0005 / 0.030:.4f} m2K/W ="
            f" steel of {1000 * KS * 0.0005 / 0.030:.0f} mm"]
    # b: network of a wall with steam on one side, room air on the other
    ho, hs, k85 = 8.0, 8000.0, wool(85)
    parts = {"steam film": 1 / hs, "steel": ls / KS, "contact": 1 / 3000,
             "wool": li / k85, "air": 1 / ho}
    tot = series(parts.values())
    out += ["", f"[b] network, h steam {hs:.0f}, h air {ho:.0f}, k wool(85) = {k85:.4f}"]
    t = 134.0
    for name, r in parts.items():
        q = 114 / tot
        t -= q * r
        out.append(f"{name:11s} R = {r:.6f}  share {100 * r / tot:7.3f} %  T after {t:7.2f} C")
    bare = 1 / hs + ls / KS + 1 / ho
    out += [f"sum {tot:.4f}, U = {1 / tot:.4f}, q = {114 / tot:.2f} W/m2",
            f"without wool: sum {bare:.5f}, U = {1 / bare:.3f}, q = {114 / bare:.1f} W/m2;"
            f" ratio {tot / bare:.2f}",
            f"h steam halved: q changes by {100 * (tot / (tot + 1 / hs) - 1):.4f} %",
            f"wool 100 mm: U = {1 / (tot + li / k85):.4f}, q = {114 / (tot + li / k85):.2f}"]
    # c: outside coefficient
    out += ["", "[c] outside of a horizontal cylinder of diameter 0.6 m, room 20 C",
            "ts (C)    Ra         h conv   h rad(0.12) h rad(0.93)"]
    for ts in (30, 35, 40, 60, 90, 134):
        h, ra = free_convection(ts, 20, 0.6)
        out.append(f"{ts:5d}  {ra:.3e} {h:8.2f} {radiation(ts, 20, .12):9.2f}"
                   f" {radiation(ts, 20, .93):10.2f}")
    # iteration of the surface temperature: plane layer of 50 mm behind the surface
    for eps in (0.12, 0.93):
        ts = 40.0
        out.append(f"emittance {eps}: passes of the surface temperature, start 40 C")
        for n in range(1, 6):
            h = outside(ts, 20, 0.612, eps)
            kk = wool((134 + ts) / 2)
            hw = kk / li
            new = (hw * 134 + h * 20) / (hw + h)
            out.append(f"  {n}: h = {h:.3f}, k = {kk:.5f}, ts = {new:.3f},"
                       f" q = {hw * (134 - new):.2f}")
            ts = new
    for eps in (0.12, 0.93):
        h, ra = free_convection(133, 20, 0.512)
        hr = radiation(133, 20, eps)
        out.append(f"bare wall at 133 C, emittance {eps}: h = {h:.2f} + {hr:.2f},"
                   f" q = {(h + hr) * 113:.0f} W/m2")
    h1, h2 = (free_convection(40, 20, 0.6, p)[0] for p in (101.325, 80.6))
    out.append(f"free convection at 80.6 kPa: {h1:.3f} -> {h2:.3f}, ratio {h2 / h1:.4f}")
    # d: pipe of 34 mm and small tube of 6 mm
    out += ["", "[d] pipe of outer radius 17 mm at 134 C, room 20 C, emittance 0.12 (cladding)",
            "thickness mm   W/m    ts C     bare pipe: emittance 0.12"]
    curve = []
    for mm in (0, 2.5, 5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100):
        w, ts = pipe_loss(134, 20, 0.017, mm / 1000, 0.12)
        v, tv = pipe_loss(134, 20, 0.003, mm / 1000, 0.12, k=0.045) if mm <= 30 else (float("nan"),) * 2
        curve.append((mm, w))
        out.append(f"{mm:8.1f} {w:9.2f} {ts:8.1f}   tube 6 mm: {v:7.2f} {tv:7.1f}")
    # constant h = 8: hand calculation of the lesson
    for r1, mm in ((0.017, 30), (0.017, 0), (0.003, 0), (0.003, 2.625), (0.003, 10)):
        r2 = r1 + mm / 1000
        rc, rh = math.log(r2 / r1) / (2 * math.pi * 0.045), 1 / (2 * math.pi * r2 * 8)
        out.append(f"h 8, k .045, r1 {1000 * r1:.0f}, wool {mm} mm: Rk = {rc:.4f},"
                   f" Rh = {rh:.4f}, loss {114 / (rc + rh):.2f} W/m")
    r2, r1 = .047, .017
    out.append("bare surfaces, coefficient of lesson c (free convection + radiation):")
    for name, ts, d, eps in (("steam pipe 34 mm, rusted", 134, .034, .80), ("steam pipe 34 mm, painted", 134, .034, .93),
                             ("steam pipe 34 mm, shiny", 134, .034, .12), ("water pipe 60 mm, painted", 80, .060, .93),
                             ("water pipe 60 mm, shiny", 80, .060, .12)):
        hc, hr = free_convection(ts, 20, d)[0], radiation(ts, 20, eps)
        w = (hc + hr) * math.pi * d * (ts - 20)
        out.append(f"  {name}: h = {hc:.2f} + {hr:.2f} = {hc + hr:.2f}, {w:.1f} W/m; 30 m {30 * w:.0f} W;"
                   f" 10 m {10 * w:.0f} W")
    for eps in (.12, .93):
        out.append(f"  tank wall 0.8 m, emittance {eps}, at 65 C: h = {outside(65, 20, .8, eps):.2f}")
    out.append(f"contact ten times worse in the wall of [b]: sum grows by {100 * 9 / 3000 / tot:.2f} %")
    out += [f"plane formula, inner area: {2 * math.pi * r1 * .045 * 114 / .03:.2f} W/m"
            f" against cylinder {2 * math.pi * .045 * 114 / math.log(r2 / r1):.2f} (wool alone)",
            f"critical radius k/h = {1000 * .045 / 8:.3f} mm"]
    # tube of 6 mm under a sleeve of hard rubber (k = 0.15, Table A.2), painted emittance
    out.append("tube 6 mm at 134 C, rubber sleeve k = 0.15, real outside coefficient, e = 0.93:")
    for mm in (0, 1, 2, 3, 5, 8, 12, 20, 30):
        w, ts = pipe_loss(134, 20, .003, mm / 1000, .93, k=.15)
        out.append(f"  {mm:2d} mm: {w:6.2f} W/m, surface {ts:6.1f} C,"
                   f" h = {outside(ts, 20, .006 + mm / 500, .93):5.2f}")
    # jacket: steam at 134 C behind a wall of 6 mm, evacuated chamber side with h = 10
    r = 1 / 8000 + .006 / KS + 1 / 10
    out += [f"jacket 134 C, chamber side at 60 C, h = 10: q = {74 / r:.0f} W/m2,"
            f" wall face at {60 + 74 / r / 10:.2f} C",
            f"30 m of the pipe, 30 mm wool, h = 8: {30 * 28.36:.0f} W; bare {30 * 97.41:.0f} W"]
    # example: storage pipe for hot water, exercise values
    for k_, r1_, t_, h_ in ((.045, .030, .040, 8.0),):
        rk = math.log((r1_ + t_) / r1_) / (2 * math.pi * k_)
        rh = 1 / (2 * math.pi * (r1_ + t_) * h_)
        out.append(f"pipe r = 30 mm, wool 40 mm, 80 C over 20 C: {rk:.4f} + {rh:.4f},"
                   f" {60 / (rk + rh):.2f} W/m; bare {60 * 2 * math.pi * r1_ * h_:.1f} W/m")
    q1 = 70 / (1 / 8000 + .004 / KS + 1 / 3000)
    q2 = 70 / (1 / 8000 + .004 / KS + .0002 / .030)
    out.append(f"tray on hot plate, 70 K: contact 3000: {q1 / 1000:.1f} kW/m2;"
               f" air gap 0.2 mm: {q2 / 1000:.2f} kW/m2")
    write_output(__file__, "a_steady",
                 [w for x in out for w in textwrap.wrap(x, 78, subsequent_indent="      ") or [""]])

    with open(os.path.join(CSV, "ch05-pipe.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("mm,pipe,tube,cond,conv\n")
        for i in range(0, 201):
            x = i * 0.25
            f = [114 / (math.log((r + x / 1000) / r) / (2 * math.pi * .045)
                        + 1 / (2 * math.pi * (r + x / 1000) * 8)) for r in (.017, .003)]
            r = .003 + x / 1000
            fh.write(f"{x},{f[0]:.4f},{f[1]:.4f},{math.log(r / .003) / (2 * math.pi * .045):.5f},"
                     f"{1 / (2 * math.pi * r * 8):.5f}\n")
    with open(os.path.join(CSV, "ch05-outside.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("ts,conv,rad12,rad93\n")
        for ts in range(22, 135, 2):
            fh.write(f"{ts},{free_convection(ts, 20, .6)[0]:.4f},{radiation(ts, 20, .12):.4f},"
                     f"{radiation(ts, 20, .93):.4f}\n")


if __name__ == "__main__":
    main()
