"""Appendix A: numbers of the worked examples and of the exercise answers.

    python companion/appA/appA_examples.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from appA_math import depth, line_fit, newton, trapezoid  # noqa: E402
from appA_units import FACTORS, FOOT, hardness  # noqa: E402
from bookdata import write_output  # noqa: E402


def two_of_three(p):
    """At least two of three independent units work; each is down with probability p."""
    q = 1 - p
    return q ** 3 + 3 * p * q ** 2


def main() -> None:
    u, a = 150 * FACTORS["Btu/(h ft2 F)"], 20 * FOOT ** 2
    h = hardness()
    th = newton(.1, 2.0)[-1]
    vol = math.pi * 1.2 ** 2 / 4 * 2.5
    b0, b1, _, _ = line_fit([0, 1, 2, 3], [6.0, 5.1, 3.9, 3.0])
    write_output(__file__, "a_examples", [
        f"U {u:.1f} W/(m2 K), A {a:.4f} m2, 36 F -> 20 K: {u * a * 20 / 1e3:.2f} kW",
        f"  other road: 108000 Btu/h = {108000 * FACTORS['Btu/h'] / 1e3:.2f} kW",
        f"hardness 12 grain/gal {12 * h['grain/US gal']:.1f}, 10 dH {10 * h['German degree']:.1f} mg/L CaCO3",
        f"  meq/L: {12 * h['grain/US gal'] / h['meq/L']:.2f}, {10 * h['German degree'] / h['meq/L']:.2f}",
        f"tank 1.2 m x 2.5 m: {vol:.3f} m3; 10 %: {vol / 10:.3f} m3, theta {th:.4f}, depth {1.2 * depth(th):.3f} m",
        f"1: {100 * FACTORS['psi'] / 1e3:.1f} kPa gauge, {100 * FACTORS['psi'] / 1e3 + 90.5:.1f} absolute",
        f"3: {8 * 1.8:.1f} min, tau {1.8 / math.log(10):.3f} min",
        f"4: {trapezoid([0, 1 / 6, 2 / 6, 3 / 6], [2, 3, 2.5, 1.5]):.3f} m3",
        f"5: {8 * math.log(101):.1f} s",
        f"6: step {math.sqrt(.008) * 10 / math.log(2):.2f}",
        f"7: {math.hypot(3, 2 * 1):.2f} %",
        f"8: {(4.5 + 20 / 4.5) / 2:.5f}, exact {math.sqrt(20):.5f}",
        f"9: slope {b1:.3f} per min, intercept {b0:.2f}, D {-1 / b1:.2f} min",
        f"10: {two_of_three(.04):.5f}",
        f"tests: 20 gfd = {20 * FACTORS['gfd'] / FACTORS['L/(m2 h)']:.1f} L/(m2 h)",
        f"  100 joints {1 - .98 ** 100:.4f}; e^-3 {math.exp(-3):.4f};"
        f" 1 % and 3 %: {math.hypot(1, 3):.2f} %; difference {math.hypot(2, 2):.2f} kPa",
    ])


if __name__ == "__main__":
    main()
