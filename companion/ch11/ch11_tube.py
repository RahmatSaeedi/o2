"""Chapter 11, lesson h: steam in a tube with one closed end during a pressure cycle.

Air fraction a(x, t), x from the closed end; uniform pressure P(t) and temperature:
    da/dt + u da/dx = D d2a/dx2,   u = -x (dP/dt)/P,   a(L, t) = air fraction in the chamber
The chamber is well mixed, and its air is diluted by pure steam at every injection.

    python companion/ch11/ch11_tube.py
"""
from __future__ import annotations

import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import write_output                 # noqa: E402
from ch11_mixture import P_EXP, diffusivity       # noqa: E402

# Pressure record of Tessarolo et al. 2020, Figure 3, read by eye: s, kPa absolute
CYCLE = [(110, 103), (150, 68), (200, 28), (250, 12), (308, 5), (350, 110), (392, 184), (430, 118),
         (480, 80), (520, 38), (560, 13), (600, 122), (638, 195), (700, 92), (760, 60), (807, 13),
         (850, 165), (900, 245), (980, 308), (1175, 308)]
# WVF at the closed end, same figure, read by eye: tube length m -> {time: fraction}
MEASURED = {0.7: {392: .27, 638: .47, 1000: .90, 1170: .95},
            0.5: {392: .18, 638: .46, 1000: .97, 1170: .98}}


def solve_tridiagonal(lo, mid, hi, b):
    n, c, d = len(b), hi.tolist(), b.tolist()
    lo, mid = lo.tolist(), mid.tolist()
    c[0] /= mid[0]
    d[0] /= mid[0]
    for i in range(1, n):
        m = mid[i] - lo[i] * c[i - 1]
        c[i] /= m
        d[i] = (d[i] - lo[i] * d[i - 1]) / m
    for i in range(n - 2, -1, -1):
        d[i] -= c[i] * d[i + 1]
    return np.array(d)


def penetrate(L, cycle, T=130.0, diffuse=1.0, cells=160, dt=0.5, air0=1.0):
    """Air fraction at the closed end and profiles; returns times, pressure, a(0), a(x)."""
    x = np.linspace(0, L, cells + 1)
    a = np.full(cells + 1, air0)
    dx = L / cells
    ts, ps = np.array([c[0] for c in cycle], float), np.array([c[1] for c in cycle], float)
    t, P, ch, out = ts[0], ps[0], air0, []
    while t < ts[-1] - 1e-9:
        Pn = float(np.interp(t + dt, ts, ps))
        if Pn > P:
            ch *= P / Pn                          # only steam enters the chamber
        rate = np.log(Pn / P) / dt                # (dP/dt)/P
        D = diffuse * diffusivity(T, (P + Pn) / 2)
        r, cu = D * dt / dx ** 2, -x * rate * dt / (2 * dx)
        lo, hi, main_ = -r - cu, -r + cu, np.full(cells + 1, 1 + 2 * r)   # central
        lo[0], hi[0], main_[0] = 0, -2 * r, 1 + 2 * r      # closed end: zero gradient
        lo[-1], hi[-1], main_[-1] = 0, 0, 1
        b = a.copy()
        b[-1] = ch
        a = solve_tridiagonal(lo, main_, hi, b)
        t, P = t + dt, Pn
        out.append((t, P, a[0], ch))
    return np.array(out), x, a


def teaching_cycles():
    """The chapter's own cycle: vacuum 10, steam 100, exposure 304 kPa; 60 s down, 45 s up."""
    out = {}
    for n in (1, 4):
        c = [(0, 101.3), (90, 10)]
        for _ in range(n - 1):
            c += [(c[-1][0] + 45, 100), (c[-1][0] + 105, 10)]
        c += [(c[-1][0] + 240, P_EXP)]
        c += [(c[-1][0] + 240, P_EXP)]
        out[f"{n} pulse(s)"] = c
    return out


def main() -> None:
    curves, rows = {}, []
    lines = ["model against the record of Tessarolo et al. 2020 (read by eye)",
             "WVF = steam partial pressure at the closed end / 304 kPa",
             "L m   t s    measured   model   model without diffusion"]
    for L, rec in MEASURED.items():
        full, _, _ = penetrate(L, CYCLE)
        none, _, _ = penetrate(L, CYCLE, diffuse=1e-9)
        curves[L] = full
        for t, m in rec.items():
            v = [np.interp(t, o[:, 0], (1 - o[:, 2]) * o[:, 1]) / P_EXP for o in (full, none)]
            lines.append(f"{L:.1f} {t:6d} {m:10.2f} {v[0]:8.2f} {v[1]:8.2f}")
    lines.append("air column at 304 kPa without mixing, L Pv/Pe, Pv = 13 kPa:")
    lines += [f"{L:.1f} m: {L * 13 / P_EXP * 1000:.1f} mm" for L in MEASURED]
    lines.append("other assumptions, 0.7 m at 638, 1000 s:")
    for name, kw in (("tube at 100 C", {"T": 100.0}), ("D 20 % lower", {"diffuse": .8}),
                     ("320 cells", {"cells": 320, "dt": .25})):
        o, _, _ = penetrate(.7, CYCLE, **kw)
        lines.append(f"  {name:14s}" + " ".join(f"{np.interp(t, o[:, 0], (1 - o[:, 2]) * o[:, 1]) / P_EXP:.3f}"
                                               for t in (638, 1000)))
    for name, cyc in teaching_cycles().items():
        lines.append(f"{name}: air at the closed end, start of exposure and after 240 s")
        for L in (.15, .25, .5, 1.0):
            o, _, _ = penetrate(L, cyc, cells=100, dt=1.0)
            lines.append(f"  {L:.2f} m {np.interp(cyc[-2][0], o[:, 0], o[:, 2]):.4f} {o[-1, 2]:.4f}")
    lines.append(f"D at 130 C: {diffusivity(130, 10):.2e} (10 kPa), {diffusivity(130, 100):.2e} (100), "
                 f"{diffusivity(130, P_EXP):.2e} m2/s (304)")
    for P, t in ((10, 60), (P_EXP, 60)):
        lines.append(f"spread length sqrt(4 D t), {P:.0f} kPa, {t} s: {(4 * diffusivity(130, P) * t) ** .5:.3f} m")
    write_output(__file__, "tube", lines)
    with open(os.path.join(ROOT, "diagrams", "data", "ch11-tube.csv"), "w", newline="\n", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["t", "p", "w70", "w50"])
        a, b = curves[.7], curves[.5]
        for k in range(0, len(a), 6):
            w.writerow([f"{a[k, 0]:.0f}", f"{a[k, 1]:.2f}"]
                       + [f"{100 * (1 - o[k, 2]) * o[k, 1] / P_EXP:.2f}" for o in (a, b)])


if __name__ == "__main__":
    main()
