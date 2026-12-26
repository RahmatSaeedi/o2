"""Appendix G: acceptance limits on a form, and the numbers of examples and exercises.

    python companion/appG/appG_limits.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read, write_output  # noqa: E402

HOURS = 8760


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def acceptance(limit, uc, k, side):
    """Limit for the reading. side = +1: at least `limit`; -1: at most `limit`."""
    return limit + side * k * uc


def chance(reading, limit, uc, side):
    """Probability that the true value meets the limit (normal error, no other knowledge)."""
    return phi(side * (reading - limit) / uc)


def bypass(hours, q):
    """Yearly event frequency divided by the frequency without bypass."""
    b = hours / HOURS
    return 1 + b * (1 - q) / q


def before_valve(generator, main, branch):
    """Pressure before the reducing valve, kPa absolute: P^2 falls by K m^2 in the main and in the branch.

    Constants and flows as printed in chapter 40 (kPa^2/(kg/h)^2; kg/h).
    """
    return math.sqrt(generator ** 2 - 4.12 * main ** 2 - 0.83 * branch ** 2)


def last_sample_day(decision, steps, window_end):
    return min(decision - sum(steps), window_end)


def main():
    leak = constant("leak_test_limit_10min")
    ur = 0.05
    ud = math.sqrt(2) * ur
    q = 0.01
    curve = [f"{x},{chance(x, 650, 5, 1):.5f}" for x in range(636, 669)]
    folder = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    with open(os.path.join(folder, "appG-limit.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("x,p\n" + "\n".join(curve) + "\n")
    cycles_day = 13.7
    write_output(__file__, "limits", [
        f"pressure: limit 650, u 5, k 2: {acceptance(650, 5, 2, 1):.0f}; P(k=2) {phi(2):.3f}, P(1.645) {phi(1.645):.3f}",
        f"  reading 654: P {chance(654, 650, 5, 1):.3f}; reading 650: {chance(650, 650, 5, 1):.2f}",
        f"temperature: {acceptance(134, .147, 1.645, 1):.3f} C",
        f"leak: u of the difference {ud:.4f} kPa; limit {acceptance(leak, ud, 1.645, -1):.3f} kPa",
        f"  6.10 to 7.30: rise {7.30 - 6.10:.2f}; P(true <= {leak}) = {chance(1.20, leak, ud, -1):.3f}",
        f"  loads in question: daily {math.ceil(cycles_day)}, weekly {math.ceil(cycles_day * 7)}",
        f"  as a rate: {1.20 / 10:.3f} kPa/min; scale error of 1 %: {.01 * 1.20:.3f} kPa",
        "before the reducing valve, kPa absolute:",
        f"  starts every 10 min {before_valve(694, 207, 143):.0f}; every 14 min {before_valve(765, 207, 143):.0f}",
        f"  14 min, at the lowest generator pressure, one pulse: {before_valve(724, 152, 143):.0f}",
        f"baseline: 2 sqrt2 x 3.05 % = {2 * math.sqrt(2) * 3.05:.1f} %",
        f"bypass q 0.01: doubling after {q / (1 - q) * HOURS:.1f} h; 8 h {bypass(8, q):.2f}; 720 h {bypass(720, q):.1f}",
        f"last sample day: {last_sample_day(120, (5, 15, 3, 7), 70)}; without season "
        f"{last_sample_day(120, (5, 15, 3, 7), 999)}",
        f"ex 2: dryness {acceptance(read('design', 'supply_dryness'), .008, 1.645, 1):.4f};"
        f" P(0.975) {chance(.975, .97, .008, 1):.3f}",
        f"ex 3: drain {acceptance(60, 0.5, 2, -1):.1f} C",
        f"ex 5: q 0.002 doubling after {.002 / .998 * HOURS:.1f} h; 24 h {bypass(24, .002):.2f}",
        f"ex 6: last sample day {last_sample_day(200, (2, 7, 5, 6), 175)}",
        f"cells: 1 % error, 60 cells: {1 - .99 ** 60:.2f}",
    ])


if __name__ == "__main__":
    main()
