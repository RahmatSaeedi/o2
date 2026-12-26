"""Chapter 14: numbers of the worked examples and exercises.

    python companion/ch14/ch14_exercises.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from ch14_balance import element_recovery, save  # noqa: E402
import ch14_projection as P  # noqa: E402
import ch14_scaling as S  # noqa: E402


def large(stages, T):
    """One line on an arrangement for 30 m3/h at 80 %."""
    p, res = P.project(30, .8, 1000, T, stages=stages)
    return (f"{':'.join(str(v) for v, _ in stages)} at {T} C: {p:.0f} kPa, flux {30000 / sum(v * n for v, n in stages) / 37:.1f},"
            f" largest element recovery {max(e['y'] for _, ln in res for e in ln):.3f}, concentrate per vessel "
            + ", ".join(f"{ln[-1]['qc']:.2f}" for _, ln in res) + f"; vessel loss at most {max(sum(e['dp'] for e in ln) for _, ln in res):.0f} kPa")


def main():
    b1, b2 = math.exp(.7 * element_recovery(4.5 / 10.5, 6)), math.exp(.7 * element_recovery(.75, 6))
    r = 5 ** (1 / 3)
    layer = (1 / .8 - 1) / (P.A25 * 1000)
    q1, q2 = 14.0, 10.0
    save(__file__, "exercises", [
        f"all 18 in parallel: feed {16 / 18:.3f}, concentrate {4 / 18:.3f} m3/h",
        f"all in series: first vessel mean flow 14, loss {6 * P.channel_loss(q1):.0f} kPa; 18 at mean 10: {18 * P.channel_loss(q2):.0f} kPa",
        f"recycle: beta {b1:.4f}, wall silica {80 * b1:.1f}; without: beta {b2:.4f}, {80 * b2:.1f}; flux {4500 / 222:.1f}",
        f"plan 30 m3/h, 80 %: series {math.log(.2) / math.log(.9):.1f}; elements {30000 / 18 / 37:.1f}; ratio {r:.2f};"
        f" first stage {8 / (1 + 1 / r + 1 / r ** 2):.2f}; feed {30 / .8:.1f}, per vessel {30 / .8 / 4:.2f}",
        f"1: CF {1 / .4:.2f}, silica {20 / .4:.0f}, ratio of rise 60 to 80 %: {(1 / .2) / (1 / .4):.2f}",
        f"2: y {element_recovery(.5, 6):.4f}, beta {math.exp(.7 * element_recovery(.5, 6)):.4f}",
        f"4: 5 C solubility {S.silica_solubility(5):.1f}; Y {1 - 1.074 * 20 / S.silica_solubility(5):.4f}",
        f"5: {200 / .05:.0f} h = {200 / .05 / 24:.0f} days; 2 mg/L for 5 h: {2 * 5:.0f} ppm h",
        f"6: layer {layer:.5f} m2 h MPa/L, extra {1000 * layer * 20:.0f} kPa at 20 L/(m2 h)",
        f"7: 10.0/TCF(20) = {10 / P.tcf(20):.2f} ({100 * (10 / P.tcf(20) / 12 - 1):.1f} %)",
        f"8: y1 {.8 / 8:.3f}, beta ratio at 0.10 and 0.20: {math.exp(.07):.3f}, {math.exp(.14):.3f}",
        f"9: 72 %: feed {12 / .72:.2f}, extra raw water {12 / .72 - 16:.2f} m3/h, wall silica at 75 % {100 * 1.0735:.0f}",
        f"march 1-1: A {P.A25 * 1000 * P.tcf(15):.2f}, B {P.B25 * P.tcf(15):.4f}",
        f"energies: {2640 * P.GAS / 1000:.1f} and {3020 * P.GAS / 1000:.1f} kJ/mol",
        *[large(st, T) for st in (((4, 6), (3, 6), (1, 6)), ((4, 6), (2, 6), (2, 6))) for T in (15, 25)],
    ])


if __name__ == "__main__":
    main()
