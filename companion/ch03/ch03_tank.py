"""Chapter 3: the storage tank. Level from the hourly balance; concentration in a
well-mixed tank; two RO stages; a loop.

    python companion/ch03/ch03_tank.py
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
from bookdata import ROOT  # noqa: E402


def write_output(program, name, lines):
    """Long lines are folded to the printed width."""
    bookdata.write_output(program, name, [w for s in lines for w in
                          (textwrap.wrap(s, 78, subsequent_indent="    ") if len(s) > 78 else [s])])

# m3 drawn in each hour of the day (rinse + generator makeup), assumed; total 8.00
DEMAND = [0] * 6 + [.20, .50, .80, 1.00, 1.15, 1.04, .79, .60, .50, .40, .35, .25, .20, .12, .10, 0, 0, 0]
SUPPLY, FIRST_HOUR = 0.425, 4          # m3/h of permeate; the unit runs from 04:00 to 24:00
START, AREA = 2.20, 2.0                # m3, m2


# [start: level]
def contents(start, supply, demand):
    """Volume in the tank at the end of every hour: old volume + in - out."""
    v = [start]
    for a, b in zip(supply, demand):
        v.append(v[-1] + a - b)
    return v
# [end: level]


def supply():
    return [0.0 if h < FIRST_HOUR else SUPPLY for h in range(24)]


def concentration(t, volume, flow, c0, cin):
    """Well-mixed tank of constant volume: exact solution of V dc/dt = flow (cin - c)."""
    return cin + (c0 - cin) * math.exp(-flow * t / volume)


def drain_and_fill(volume, heel, flow, c0, cin):
    """Drain to the heel, refill with cin: concentration and filling time."""
    return (heel * c0 + (volume - heel) * cin) / volume, (volume - heel) / flow


def stages(y1, y2, cf, salt1=0.0, salt2=0.0):
    """Two stages, feed 1 m3/h. salt = fraction of each stage's chloride that enters permeate."""
    p1, c1 = y1, 1 - y1
    s = cf * (1 - salt1)
    p2, c2 = y2 * c1, (1 - y2) * c1
    return p1, c1, s / c1, p2, c2, s * (1 - salt2) / c2, p1 + p2


def main() -> None:
    v = contents(START, supply(), DEMAND)
    lo, hi = min(v), max(v)
    write_output(__file__, "f_level", [
        f"demand {sum(DEMAND):.2f}, supply {sum(supply()):.2f} m3; end - start {v[-1] - v[0]:+.2f} m3",
        "hour " + " ".join(f"{h:5d}" for h in range(0, 12)),
        "V    " + " ".join(f"{x:5.2f}" for x in v[0:12]),
        "hour " + " ".join(f"{h:5d}" for h in range(12, 25)),
        "V    " + " ".join(f"{x:5.2f}" for x in v[12:25]),
        f"max {hi:.3f} at {v.index(hi)}:00, min {lo:.3f} at {v.index(lo)}:00, needed storage {hi - lo:.3f} m3",
        f"level start {v[0] / AREA:.2f} m, end {v[-1] / AREA:.2f} m",
        f"peak hour: demand {max(DEMAND)} against supply {SUPPLY}, ratio {max(DEMAND) / SUPPLY:.2f}",
        f"with 0.15 m3 below the outlet: {hi - lo + .15:.2f} m3; 3.0 m3 without it needs a start between"
        f" {START - lo:.3f} and {START + 3 - hi:.3f} m3",
        f"if supply also ran 0-4 h: +{4 * SUPPLY:.2f} m3"])
    with open(os.path.join(ROOT, "diagrams", "data", "ch03-level.csv"), "w", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["h", "V", "d", "s"])
        for h in range(25):
            k = min(h, 23)
            w.writerow([h, f"{v[h]:.4f}", DEMAND[k], supply()[k]])
    V, q, c0, cin = 3.0, 0.425, 50.0, 3.0
    tau = V / q
    t_target = tau * math.log((c0 - cin) / (5 - cin))
    n1 = drain_and_fill(V, .15, q, c0, cin)
    n2 = drain_and_fill(V, .15, q, n1[0], cin)
    write_output(__file__, "g_mixing", [
        f"tau = {tau:.3f} h; to reach 5 from 50 with inlet 3: ln {(c0 - cin) / (5 - cin):.2f} ="
        f" {math.log((c0 - cin) / (5 - cin)):.3f} tau = {t_target:.1f} h, water {t_target * q:.2f} m3",
        *[f"t = {k} tau: c = {concentration(k * tau, V, q, c0, cin):.2f}, left {math.exp(-k):.4f}" for k in range(6)],
        f"drain to 0.15 m3 and fill: {n1[0]:.2f} after {n1[1]:.2f} h, water {V - .15:.2f} m3",
        f"again: {n2[0]:.2f} after {n2[1] * 2:.2f} h, water {2 * (V - .15):.2f} m3",
        f"ratio of times {t_target / n1[1]:.1f}"])
    with open(os.path.join(ROOT, "diagrams", "data", "ch03-mixing.csv"), "w", newline="\n") as fh:
        fh.write("t,c\n" + "".join(f"{t / 2:.1f},{concentration(t / 2, V, q, c0, cin):.4f}\n" for t in range(81)))
    p1, c1, cc1, p2, c2, cc2, y = stages(.5, .4, 100)
    write_output(__file__, "h_network", [
        f"two stages: permeate {p1} + {p2}, concentrate {c1} then {c2:.2f}; recovery {y:.2f}",
        f"chloride 100 -> {cc1:.0f} -> {cc2:.1f} g/m3 (all chloride kept)",
        "loop: pump 3.0, use 0.8, return 2.2 m3/h",
        f"boiler with no blowdown: makeup 2.65, {2.65 * 3:.2f} g/day into 0.3 m3 = {2.65 * 3 / .3:.1f} g/m3 per day",
        f"blowdown halved: {3 * 2.75 / .1:.1f} g/m3, {3 * 2.75 / .1 / 42.75:.2f} times",
        f"3 % moisture carries {.03 * 3.45:.4f} t/day: boiler water {8.55 / (.2 + .03 * 3.45):.1f} g/m3",
        f"mixing 2.0 m3 of 3 and 1.0 of 100 g/m3: {(2 * 3 + 100) / 3:.1f} g/m3"])


if __name__ == "__main__":
    main()
