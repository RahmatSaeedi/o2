"""Chapter 10: survivor curves that are not straight, and the spores killed one by one.

    python companion/ch10/ch10_population.py
"""
from __future__ import annotations

import math
import random

from ch10_lethality import survivors, write_csv
from bookdata import write_output

WEAK, STRONG = (1e6, 1.0), (1e2, 4.0)       # number and D (min) of two groups; teaching values
CLUSTER = 10                                 # cells in one cluster


def mixture(t):
    return survivors(*[WEAK[0], t, WEAK[1]]) + survivors(STRONG[0], t, STRONG[1])


def clusters(t, d=1.0, n0=1e6, m=CLUSTER):
    """Clusters that still form a colony: at least one of m cells is alive."""
    s = 10 ** (-t / d)
    return n0 * -math.expm1(m * math.log1p(-s)) if s < 1 else n0


def one_by_one(n0, d, minutes, step, rng):
    """Every spore has the same chance of death in every small step."""
    chance, alive = 1 - 10 ** (-step / d), n0
    for _ in range(round(minutes / step)):
        alive -= sum(rng.random() < chance for _ in range(alive))
    return alive


def main() -> None:
    lo, hi = 0.0, 100.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if mixture(mid) > 1e-6 else (lo, mid)
    slope = 3 / math.log10(mixture(0) / mixture(3))
    fore = slope * math.log10(mixture(0) / 1e-6)
    write_output(__file__, "e_shapes", [
        *[f"{t:3d} min: mixture {mixture(t):12.4g}   clusters {clusters(t):12.4g}   single {1e6 * 10 ** -t:9.2g}"
          for t in (0, 1, 2, 3, 4, 6, 8, 12, 16, 32)],
        f"D from 0 to 3 min {slope:.3f}; forecast for 1e-6: {fore:.1f} min; true {hi:.1f} min",
        f"mean survivors at the forecast time: {mixture(fore):.3f}; probability {1 - math.exp(-mixture(fore)):.3f}",
        f"cluster shift for large t: {math.log10(CLUSTER):.1f} D",
        f"survivors 1e2 with D 4: 1e-6 after {4 * 8} min",
    ])
    write_csv("ch10-shapes.csv", ["t", "single", "mix", "cluster"],
              [(i / 10, 1e6 * 10 ** (-i / 10), mixture(i / 10), clusters(i / 10)) for i in range(0, 121)])


if __name__ == "__main__":
    main()
