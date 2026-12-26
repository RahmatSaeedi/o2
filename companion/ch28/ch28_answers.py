"""Chapter 28: the pencil calculations of the lessons, examples, self-tests and exercises.

    python companion/ch28/ch28_answers.py
"""
from __future__ import annotations

import math

import ch28_model as M
from ch28_checks import NACL_PI, out
from ch28_model import D
from ch28_sizing import needs, solubility

A = 38.7


def main():
    _, day = needs()
    rows = [f"second pass: concentrate at recovery 0.75: {1.55 * (1 / .75 - 1) * 18.75:.2f} m3/d; hours {17 + 7 / 4}",
            f"shares of the day (%): " + ", ".join(f"{k} {100 * v / day:.1f}" for k, v in needs()[0].items()),
            f"two half trains, one lost: {.6 * 24:.1f} m3/d",
            f"catch-up: 4 h {.859 * 4 / (1.2 - .859):.1f} h; two trains {.859 * 4 / (2.4 - .859):.1f}; 6 h {.859 * 6 / (1.2 - .859):.1f}",
            f"wall silica at recovery 0.85: {1.1 * 22 / .15:.0f}; margin {100 * (1 - 1.1 * 22 / .3 / solubility(10)):.1f} %",
            f"feed saved by 0.75 in summer: {day / .7 - day / .75:.2f} m3/d",
            f"Langelier: log F {math.log10(1 / .3):.3f}, change {2.9 * math.log10(1 / .3):.2f}, softener {math.log10(58 / 1.0806):.2f}",
            f"salt error if permeate were zero: {100 * .7 * 16 / (715.8 - .7 * 16):.1f} %",
            f"flow rule: J A {1.2 / 9:.4f}; stage 2 {.7 + 3 * 1.2 / 9:.2f}; stage 1 {2 * (.7 + 3 * 1.2 / 9):.2f}; one line {.7 + 1.2:.2f}",
            f"  self-test {2 * (.7 + 2 * .12):.2f}; 12 elements {2 * (.7 + 4 * 1.7 / 12):.2f} and {.7 + 4 * 1.7 / 12:.2f},"
            f" recycle {2 * (.7 + 4 * 1.7 / 12) - 1.7 / .7:.2f}; 1.7 on 9 {2 * (.7 + 3 * 1.7 / 9):.2f}, J A {1.7 / 9:.3f}"]
    d = M.SHEET
    loss = M.LOSS * (.37917 / .15 * (1 - .075)) ** 1.7
    rows += [f"A_w with the loss of the test element: {d['J'] / (d['ndp'] - loss / 2):.2f} ({100 * (d['ndp'] / (d['ndp'] - loss / 2) - 1):.1f} %)",
             f"flux part of the pressure: {100 * 1.023 / 1.188:.0f} %",
             f"seasons by hand: 10 to 26 C {18.52 / (A * .8) * (1 / M.tcf(26) - 1 / M.tcf(10)):.3f} MPa; 26 to 18 C {18.52 / (A * .8) * (1 / M.tcf(18) - 1 / M.tcf(26)):.3f}",
             f"carbon: {.290 / (1.2 / .7) * 60:.1f} min, two trains {.290 / (2.4 / .7) * 60:.1f}, Kabul {.290 / 2 * 60:.1f}",
             f"without return of the second-pass concentrate: {day / .7 / (day - 5.1287):.2f}; soft water +{100 * 5.1287 / 24.337:.0f} %",
             f"high day by one train in 24 h: {100 * 28.8 / 30.134:.0f} %"]
    y = 1 - .7 ** (1 / 3)
    b, mean = M.beta(y), M.mean_ratio(.3) * 1400
    first = 13.9 / (A * M.tcf(15) * .8)
    drop = sum(M.LOSS * (1 - .1 * (i + .5)) ** 1.7 for i in range(3))
    rows += [f"clinic: J {300 / 21.6:.2f}, y {y:.3f}, beta {b:.3f}, mean {mean:.0f}, pi per mg/L {NACL_PI:.3e}",
             f"  parts {first:.3f} + {NACL_PI * b * mean:.3f} + {drop / 2:.4f} + 0.05 = {first + NACL_PI * b * mean + drop / 2 + .05:.3f} MPa",
             f"wells: S {solubility(20):.1f}, {solubility(5):.1f}, ratio {solubility(5) / solubility(20):.2f}; limits {1 - 33 / solubility(20):.3f},"
             f" {1 - 19.8 / solubility(5):.3f}; concentrate {20 * (1 / .65 - 1):.1f} and {20 * (1 / .7 - 1):.1f}",
             f"exercise 1: {3200 / 24 / 7.2:.1f}; exercise 2: wall {1.1 * 22 / .25:.1f}, T {731 / (4.52 - math.log10(1.1 * 22 / .25)):.1f} K",
             f"exercise 4: {18.5 / (A * M.tcf(18)):.3f}, sum {18.5 / (A * M.tcf(18)) + .165:.3f}",
             f"exercise 8: factor {10 ** .6:.2f}, CO2 {D('raw_carbon_dioxide') / 10 ** .6:.1f} mg/L",
             f"exercise 9: flux {1700 / 64.8:.1f}"]
    out("g_pencil", rows)


if __name__ == "__main__":
    main()
