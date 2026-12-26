"""Appendix C: numbers of the worked examples and of the exercise answers.

    python companion/appC/appC_examples.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read, write_output  # noqa: E402
from steam import liquid, saturated, t_sat, throttle  # noqa: E402
import appC_change as G  # noqa: E402
import appC_sheet as S  # noqa: E402


def main():
    a, b = saturated(p=500), saturated(p=200)
    h1 = a.hf + 0.97 * a.hfg
    r = throttle(500, 200, chi1=0.97)
    out = ["example 1: 500 kPa abs, dryness 0.97, throttled to 200 kPa abs",
           f"  500: hf {a.hf:.2f} hfg {a.hfg:.2f};  200: t {b.t:.2f} hf {b.hf:.2f} hfg {b.hfg:.2f}",
           f"  h1 {h1:.2f}  chi2 by hand {(h1 - b.hf) / b.hfg:.4f}  program {r.chi:.4f} {r.phase} {r.t:.2f} C"]
    x = S.blowdown(1, 30, 400)
    B = S.blowdown(300, 30, 400)
    out += ["example 2: S 300, c_f 30, c_b 400", f"  x {x:.5f}  B {B:.2f}  in {S.salt_in(300, B, 30):.0f}  out {B * 400:.0f}"]
    more = G.M.run(change={"peak_day_factor": 1.4})
    u = read("design", "units_design_day") * 1.4 / 1.25
    n = read("design", "cycles_per_sterilizer_day")
    k = math.ceil(u / read("design", "units_per_cycle"))
    out += ["example 3: peak-day factor 1.4", f"  hand: units {u:.1f}, loads {u / 6.8:.2f} -> {k}, machines {k / n:.2f} -> {math.ceil(k / n)}",
            f"  program: units {more['units_design_day']:.1f}, loads {more['cycles_design_day']}, machines {more['sterilizers_duty']}"]
    p = 210 + read("design", "atmospheric_pressure")
    out += [f"exercise 1: {p:.2f} kPa abs, {t_sat(p):.2f} C; 210 taken as absolute {t_sat(210):.2f} C"]
    try:
        liquid(101.325, 110)
    except ValueError as e:
        out += ["exercise 2: " + str(e)[:62]]
    out += [f"exercise 4: {S.chance_of_error(50, 0.01):.3f}; share for 5 percent: {1 - 0.95 ** (1 / 50):.5f}"]
    q = S.blowdown(**S.INPUT)
    tau = S.WATER / q
    t = tau * math.log((1 - S.INPUT['feed_salt'] / S.INPUT['limit']) / 0.05)
    out += [f"exercise 5: tau {tau:.2f} d, 95 percent after {t:.1f} d",
            f"  follow gives {S.follow(S.INPUT['steam'], q, S.INPUT['feed_salt'], S.WATER, t):.1f} mg/L"]
    out += [f"exercise 6: with droplets {S.with_droplets():.0f} mg/L; five machines can do {5 * n:.1f} loads"]
    write_output(__file__, "i_examples", out)


if __name__ == "__main__":
    main()
