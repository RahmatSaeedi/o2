"""Chapter 42: numbers of the worked examples and of the answers.

    python companion/ch42/ch42_examples.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import read  # noqa: E402
from ch42_base import save  # noqa: E402
import ch42_leak as K  # noqa: E402
import ch42_membrane as M  # noqa: E402
import ch42_programme as G  # noqa: E402
import ch42_replace as P  # noqa: E402

WEEKS = [(1, 14.2), (2, 14.0), (3, 14.6), (4, 15.1), (5, 15.0), (6, 15.7), (7, 15.6), (8, 16.2)]
T6 = 2.447                                               # Student t, 6 degrees of freedom


def band(f, t, factor):
    return f["rm"] + f["g"] * (t - f["tm"]), factor * f["s"] * math.sqrt(1 + 1 / f["n"] + (t - f["tm"]) ** 2 / f["stt"])


def main():
    f = K.line(WEEKS)
    rows = ["EXAMPLE 1: conductivity of permeate, uS/cm, limit 20",
            f"  mean week {f['tm']:.1f}, mean {f['rm']:.3f}, Stt {f['stt']:.0f}, Str {f['str']:.2f}, slope {f['g']:.3f}, s {f['s']:.4f}",
            f"  line at 20 in week {f['tm'] + (20 - f['rm']) / f['g']:.1f}"]
    t = 8.0
    while sum(band(f, t, T6)) < 20:
        t += 0.01
    rows.append(f"  upper band at 20 in week {t:.1f}")
    for w in (12, 16, 17, 18):
        c, h = band(f, w, T6)
        rows.append(f"  week {w}: {c:.2f} +- {h:.2f} -> {c + h:.2f}")
    lam = 1 / 8
    rows += ["EXAMPLE 2: closing valve, one hidden failure in 8 years, 2 demands a year",
             f"  wanted U {1 / 50 / 2:.3f}; interval {2 * .01 / lam:.3f} a = {2 * .01 / lam * 365:.0f} d",
             f"  six months: U {lam * .5 / 2:.5f}, event every {1 / (2 * lam * .5 / 2):.0f} a; exact U {P.unavailable(lam, .5):.4f}"]
    pk, ph = read("design", "atmospheric_pressure_kabul"), read("design", "atmospheric_pressure")
    rows += ["EXAMPLE 3: same hole in Kabul", f"  P_atm {pk} / {ph} = {pk / ph:.4f}; 0.088 -> {0.088 * pk / ph:.4f}; hole at the limit {0.325 * math.sqrt(ph / pk):.3f} mm"]
    rows += ["ANSWERS", f"  1 chamber 0.50 m3: hole {0.325 * math.sqrt(.5 / read('design', 'chamber_volume')):.3f} mm",
             f"  2 filter: s {0.9 / 1.128:.3f}, limits {14 - 2.7 / 1.128:.2f} {14 + 2.7 / 1.128:.2f}",
             f"  4 seal {P.best(2, 24, 1, 8):.2f} months; failures in it {(P.best(2, 24, 1, 8) / 24) ** 2:.3f}",
             f"  5 membrane {M.permeability(0.99, 11):.2f} / {M.permeability(0.68, 22):.2f} = {M.permeability(0.99, 11) / M.permeability(0.68, 22) - 1:+.3f}",
             f"  6 generator 1 %: {2 * .01 * 4000:.0f} h = {2 * .01 * 4000 / 24:.1f} d",
             f"  7 conductivity meter {(10 - 3) / .9:.1f} months",
             f"  8 doubling 5 d: {5 * math.log2(10):.1f} d to the limit, first sample {5 * math.log2(10) - 8:.1f} d, then {G.interval(5, 7):.0f} d",
             f"  9 mean 1.5: at most 3 {G.at_most(3, 1.5):.4f}, at most 4 {G.at_most(4, 1.5):.4f}",
             f"  self test e 2: permeability ratio at equal pressure, 22 to 12 C: flux factor {M.tcf(12) / M.tcf(22):.3f}",
             f"  self test k 2: MTBF 3000, f 0.3: {3000 / 3240:.4f}; f 0: {1500 / 1524:.4f}",
             f"  self test d 1: C2 x 8: factor {8 ** (-1 / 3):.3f}"]
    f3 = K.line(K.readings()[30:])
    s0 = K.individuals([r for _, r in K.readings()[:30]])[2]
    a7 = K.LIMIT - 7 * f3["g"] - 3 * s0
    rows += [f"  11 weekly leak test: action level {a7:.4f}, line there on day {K.first_day(f3, a7, False):.1f};"
             f" time saved {15 / 60 * 5 * (350 - 50):.0f} h a year"]
    save(__file__, "examples", rows)


if __name__ == "__main__":
    main()
