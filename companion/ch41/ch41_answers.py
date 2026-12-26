"""Chapter 41: numbers of the examples, exercises and self-tests.

    python companion/ch41/ch41_answers.py
"""
from __future__ import annotations

import math
import os
import sys
from statistics import mean, stdev

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import constant, write_output  # noqa: E402
from ch41_count import at_most, bound_no_failure  # noqa: E402
from ch41_evidence import equilibration, lethal_rate, signal  # noqa: E402
from ch41_probes import T_LOW, guard_band, lower_limit, tolerance_factor  # noqa: E402
from steam import p_sat  # noqa: E402


def main():
    out = [f"exercise 1: 8 of 8: {bound_no_failure(8):.4f}; 3/n {3 / 8:.3f}; 0.05^(1/8) {.05 ** .125:.3f}",
           f"exercise 2: 15 of 15: {bound_no_failure(15):.4f}"]
    parts = (.05, .10 / math.sqrt(3), .10 / math.sqrt(3), .05)
    u = math.sqrt(sum(x * x for x in parts))
    out += [f"exercise 3: u_c {u:.4f}, w {guard_band(u):.4f}, limit {T_LOW + guard_band(u):.3f}"]
    x = (135.4, 134.9, 135.6, 134.8)
    out += [f"exercise 4: mean {mean(x):.3f} s {stdev(x):.4f} k {tolerance_factor(4):.3f}"
            f" limit {lower_limit(x):.2f}"]
    dl = 2 / lethal_rate(134) * 60
    out += [f"exercise 5: D/L {dl:.3f} s, t {dl * math.log10(1e5 / -math.log(.95)):.1f} s"]
    out += [f"exercise 6: p_sat(135.3) {p_sat(135.3):.1f}, (134.8) {p_sat(134.8):.1f}, "
            f"(134.3) {p_sat(134.3):.1f}; y {1 - p_sat(134.8) / p_sat(135.3):.4f} "
            f"{1 - p_sat(134.3) / p_sat(135.3):.4f}"]
    out += [f"exercise 7: mean trials at theta 0.5: {1 / .5 ** 3:.1f}; at 0.2: {1 / .8 ** 3:.2f}"]
    out += [f"exercise 8: theta 0.05, n 92 and 93, at most 1 failure: {at_most(1, 92, .05):.4f} "
            f"{at_most(1, 93, .05):.4f}"]
    out += [f"self-test: tau 20 s, gap 6.7, margin 1.5: {equilibration(20, 6.7, 1.5):.1f} s",
            f"self-test: shift 2: {1 / signal(2):.1f}"]
    for v in ((134.25, 134.90, 135.60), (135.00, 135.05, 134.98)):
        out += [f"two machines: mean {mean(v):.3f} s {stdev(v):.3f} limit {lower_limit(v):.2f}"]
    p2 = 7.20 * 333.15 / 330.15
    lim = constant("leak_test_limit_10min")
    out += [f"leak: corrected {p2:.3f}, rise {p2 - 6:.3f}, seen {7.20 - 6:.2f}, accept {lim - 1.645 * .05:.3f}"]
    write_output(__file__, "e_answers", out)


if __name__ == "__main__":
    main()
