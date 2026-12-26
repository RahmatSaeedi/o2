"""Chapter 14: water and salt balances of an element, a vessel and an array.

    python companion/ch14/ch14_balance.py
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import write_output  # noqa: E402


def save(program, name, rows):
    """write_output with long lines broken at a space."""
    write_output(program, name, [x for r in rows for x in (textwrap.wrap(r, 76, subsequent_indent="    ",
                 drop_whitespace=True) if len(r) > 78 else [r])])


def cf_box(Y, R):
    """Concentrate/feed ratio when the average permeate concentration is (1-R) c_f."""
    return (1 - Y * (1 - R)) / (1 - Y)


def cf_path(Y, R):
    """Concentrate/feed ratio when every small area rejects R of the LOCAL water."""
    return (1 - Y) ** (-R)


def cp_path(Y, R):
    """Average permeate/feed ratio that belongs to cf_path."""
    return (1 - (1 - Y) ** (1 - R)) / Y


def mean_ratio(Y):
    """Average concentrate-side/feed ratio, weighted by permeate, for R = 1."""
    return -math.log(1 - Y) / Y


def march(Y, R, n=100_000):
    """Second route: remove the permeate drop by drop and keep the books."""
    q, s, sp, dq = 1.0, 1.0, 0.0, Y / n
    for _ in range(n):
        ds = (1 - R) * s / q * dq
        q, s, sp = q - dq, s - ds, sp + ds
    return s / q, sp / Y


def element_recovery(Y, n):
    """Recovery of each of n equal elements in series."""
    return 1 - (1 - Y) ** (1 / n)


def main():
    Qf, Qp, cf = 16.0, 12.0, 1000.0
    Y = Qp / Qf
    r = 0.98
    cc, cp = march(Y, r)
    rows = [f"feed 16, permeate 12, concentrate {Qf - Qp:.1f} m3/h; Y = {Y:.2f}; salt in {Qf * cf / 1000:.1f} kg/h",
            "", "Y      1/(1-Y)   path R=0.98   cp/cf path   mean ratio"]
    rows += [f"{y:4.2f} {1 / (1 - y):9.3f} {cf_path(y, r):11.3f} {cp_path(y, r):12.4f} {mean_ratio(y):11.3f}"
             for y in (.5, .6, .7, .75, .8, .85, .9, .95)]
    rows += ["", f"drop by drop at Y=0.75, R=0.98: {cc:.4f} {cp:.4f}",
             f"box model with R_total = 1-cp/cf = {1 - cp:.4f}: {cf_box(Y, 1 - cp):.4f}",
             f"box model with 0.98: {cf_box(Y, .98):.4f}",
             "", "elements in series   recovery of each at Y=0.75   at Y=0.85"]
    rows += [f"{n:3d} {element_recovery(.75, n):20.4f} {element_recovery(.85, n):20.4f}" for n in (1, 6, 12, 18)]
    rows += [f"needed for 0.10 each at 0.75: {math.log(.25) / math.log(.9):.2f}",
             f"needed for 0.10 each at 0.85: {math.log(.15) / math.log(.9):.2f}",
             f"stage recovery, two equal stages at 0.75: {1 - .25 ** .5:.3f}; staging ratio {(1 - .75) ** -.5:.3f}",
             f"three equal stages at 0.85: ratio {(1 - .85) ** (-1 / 3):.3f}",
             f"area 18 elements: {18 * 37:.0f} m2; flux {12000 / (18 * 37):.2f} L/(m2 h)",
             f"saved raw water 75 -> 85 %: {12 / .75 - 12 / .85:.2f} m3/h; feed {12 / .85:.2f}, concentrate {12 / .85 - 12:.2f}",
             f"75 -> 77 %: {12 / .75 - 12 / .77:.2f} m3/h; 85 -> 90 %: {12 / .85 - 12 / .9:.2f} m3/h"]
    # concentrate recycle: one 6-element vessel
    f, y, qr = 6.0, .75, 4.5
    p = f * y
    c = f - p
    inlet = f + qr
    cin = (f * 1 + qr * 4) / inlet
    rows += ["", f"recycle: fresh {f}, permeate {p}, to drain {c}, recycled {qr} m3/h",
             f"vessel inlet {inlet:.1f}, vessel outlet {c + qr:.1f}, vessel recovery {p / inlet:.4f}, inlet conc {cin:.4f} cf",
             f"element recovery without {element_recovery(.75, 6):.4f}, with {element_recovery(p / inlet, 6):.4f}"]
    save(__file__, "balance", rows)
    with open(os.path.join(HERE, "..", "..", "diagrams", "data", "ch14-cf.csv"), "w", newline="\n") as fh:
        fh.write("Y,cf,mean\n" + "".join(f"{y:.3f},{1 / (1 - y / 100):.4f},{mean_ratio(y / 100):.4f}\n"
                                         for y in [0.5 + .5 * i for i in range(184)]))


if __name__ == "__main__":
    main()
