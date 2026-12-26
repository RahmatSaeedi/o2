"""Chapter 10: worked examples, exercises, and what a negative indicator shows.

    python companion/ch10/ch10_answers.py
"""
from __future__ import annotations

import math

from ch10_lag import f0_exact
from ch10_lethality import D_REF, activation_energy, d_from_negatives, lethal_rate, survivors, trapezoid
from bookdata import write_output


def f0_shown(n0, d, chance=0.05):
    """F0 at which an indicator shows no growth with probability `chance`.

    chance 0.05: a negative result makes every smaller F0 unlikely (what it shows).
    chance 0.95: the F0 needed to make a negative result almost certain."""
    return d * (math.log10(n0) - math.log10(-math.log(chance)))


def at_most(k, n, p):
    """Probability of k or fewer successes in n trials."""
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def d_interval(n0, minutes, negative, units, tail=0.025):
    """Exact 95 % interval of D from the number of units without growth."""
    def solve(f):                                   # f falls from positive to negative
        lo, hi = 1e-9, 1 - 1e-9
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
        return lo
    high = solve(lambda p: at_most(negative, units, p) - tail)
    low = solve(lambda p: tail - (1 - at_most(negative - 1, units, p)))
    return [minutes / math.log10(n0 / -math.log(p)) for p in (high, low)]


def main() -> None:
    d126 = 1.8 * 10 ** (-4.9 / 9)
    r = math.log10(50) + 6
    left, d = d_from_negatives(2.6e6, 12, 8, 20)
    m14 = survivors(2.6e6, 14, d)
    rec = [(0, 110), (2, 118), (4, 121.1), (6, 121.1), (8, 112)]
    zq = 10 / math.log10(12)
    p17 = math.exp(-survivors(2.6e6, 12, 1.7))
    ends = d_interval(2.6e6, 12, 8, 20)
    write_output(__file__, "f_answers", [
        f"example 1: D126 {d126:.4f} min, r {r:.3f}, t {r * d126:.3f} min, F at 121.1 {1.8 * r:.2f},"
        f" F0 {r * d126 * lethal_rate(126):.2f}",
        f"example 2: left {left:.4f}, D {d:.3f}; 14 min: mean {m14:.4f}, one unit {math.exp(-m14):.3f}",
        f"  expected {20 * math.exp(-m14):.1f} of 20; all 20 without growth {math.exp(-20 * m14):.3f}",
        f"  with D 1.7: one unit without growth {p17:.3f}, 8 or fewer of 20 {at_most(8, 20, p17):.1e}",
        f"  95 % interval of D from 8 of 20: {ends[0]:.2f} to {ends[1]:.2f} min",
        f"negative indicator, 5 % limit: 1e5, D 1.5: F0 {f0_shown(1e5, D_REF):.2f}",
        f"  log reduction {f0_shown(1e5, D_REF) / D_REF:.2f}; 1e6, D 2: {f0_shown(1e6, 2):.2f}",
        f"  1000 spores at that F0: mean {survivors(1000, f0_shown(1e5, D_REF), D_REF):.4f}",
        f"no growth with 95 %: mean {-math.log(.95):.4f}",
        f"  1e5, D 1.5: F0 {f0_shown(1e5, D_REF, .95):.2f}; 1e6, D 2: {f0_shown(1e6, 2, .95):.2f}",
        f"ex 1: L(118) {lethal_rate(118):.4f}, minutes {15 / lethal_rate(118):.1f}",
        f"ex 2: {2 * 10} and {2 * 7} min",
        *[f"ex 3: D {x}: killed per minute {100 * (1 - 10 ** (-1 / x)):.1f} %" for x in (.5, 1.5, 2)],
        f"ex 4: D {150 / 4} min, end point 10^{1 - 30 / 37.5:.2f} = {10 ** (1 - 30 / 37.5):.2f}",
        "ex 5: L " + " ".join(f"{lethal_rate(T):.4f}" for _, T in rec) + f"; F0 {trapezoid(rec):.3f}",
        f"ex 6: {10 ** .2:.3f} {10 ** -.2:.3f}",
        f"ex 7: at 10 min {survivors(10, 10, 3):.2e}; true time {3 * 7} min",
        f"ex 8: F0 of the instrument after 1 min {f0_exact(1):.3f}; chamber {lethal_rate(134):.1f}",
        f"ex 9: z {zq:.2f} C, E {activation_energy(zq) / 1000:.0f} kJ/mol",
        f"one in {1 / (1 - math.exp(-survivors(1000, f0_exact(3.5), D_REF))):.0f} instruments",
        f"log10 values: E ratio 134/121 F0 {3 * lethal_rate(134) / (15 * lethal_rate(121)):.2f}",
    ])


if __name__ == "__main__":
    main()
