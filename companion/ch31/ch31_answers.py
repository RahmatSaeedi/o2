"""Chapter 31: numbers of the worked examples, exercises and self-tests.

    python companion/ch31/ch31_answers.py     # writes expected/z_answers.txt
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402
from ch31_loop import AIR, D, a0_rate, darcy, friction, supply, viscosity, water  # noqa: E402
from ch31_quality import after_bed, co2_conductivity, contact, salt_conductivity  # noqa: E402

PI = math.pi


def main():
    out = ["example 1: 10 stations, 0.50 m/s, 90 m"]
    for d in (16.0, 22.1):
        b, s, u = supply(0.30, 0.50, d)
        dp, _, re = friction(s, 90, d)
        out.append(f"  d {d}: return {b:.4f} supply {s:.4f} u {u:.4f} Re {re:.0f} f {darcy(re, 1.5e-3 / d):.4f} "
                   f"dp {dp:.1f} elem {s * 1000 / 25 / 7.2:.2f}")
    t1 = contact(100, 1.2)
    c1 = after_bed(1.5, .4, t1)
    need = math.log(15) / .4
    out += [f"example 2: t {t1:.2f} c1 {c1:.4f} c2 {after_bed(c1, .4, t1):.4f}; need {need:.3f} min = {need * 20:.1f} L",
            f"  both trains, 135 L: {contact(135, 2.4):.3f} min each, c1 {after_bed(1.5, .4, contact(135, 2.4)):.4f} "
            f"c2 {after_bed(1.5, .4, 2 * contact(135, 2.4)):.4f}"]
    rho, cp = water(83)
    m = 0.83 * rho / 3600 * cp * 1000
    end = 18 + (83 - 18) * math.exp(-.26 * 100 / m)
    out += [f"example 3: water {rho:.1f} kg/m3 {cp:.3f} kJ/(kg K), m cp {m:.1f} W/K, end {end:.2f}, rate {a0_rate(end):.3f}, 600 needs {600 / a0_rate(end):.0f} s; "
            f"at 83: {600 / a0_rate(83):.0f}"]
    b, s, u = supply(0.90, 0.60, 22.1)
    out += [f"answer with 0.46 m/s: {supply(.72, .46, 22.1)[1]:.3f} m3/h, elements {supply(.72, .46, 22.1)[1] * 1000 / 180:.2f}",
            f"ex 1: return {b:.4f} supply {s:.4f} u {u:.3f} elements {s * 1000 / 180:.2f}",
            f"ex 2: d for return = draw {math.sqrt(.72 / 3600 / .6 / (PI / 4)) * 1000:.2f} mm",
            f"ex 3: {1.5 * .05:.3f} {1.5 * .20:.3f} {1.5 * .04:.3f}"]
    h6, k6 = co2_conductivity(6.0)
    h12, k12 = co2_conductivity(12.0)
    out += [f"ex 4: 6 mg/L {h6:.4g} {k6:.3f}; 12 mg/L {h12:.4g} {k12:.3f}, ratio {k12 / k6:.3f}",
            f"ex 5: {1 - 6 / 40:.3f} {1 - 2 / 40:.4f}",
            f"ex 6: tau {6.74 / 1.0086:.3f}, 0.4 mg/L {6.74 / 1.0086 * math.log(.4 / .3):.3f} h; after 4 h "
            f"{.4 * (1 - math.exp(-4 / (6.74 / 1.0086))):.3f}",
            f"ex 7: {2.0 * 10 / 60 * 1000:.1f} L, added {2000 / 6 - 290:.1f}; both trains {4000 / 6:.0f}",
            f"ex 8: 90 min at 72: {5400 * a0_rate(72):.0f}; with 10 min at 78 {600 * a0_rate(78):.0f}",
            f"ex 9: {3 / 3:.1f} per mL, volume for 0.1 {-math.log(.05) / .1:.1f} mL",
            f"ex 10: {supply(.72, .6, 34.8)[1]:.3f} m3/h; end velocity if 1.55: "
            f"{(1.55 - .72) / 3600 / (PI / 4 * .0348 ** 2):.3f} m/s; elements {supply(.72, .6, 34.8)[1] * 1000 / 180:.1f}",
            f"ex 11: standing 45 min; volume pumped in 15 min {1550 / 4:.0f} L = {1550 / 4 / D('dialysis_loop_volume'):.1f} loops",
            f"viscosity 15 C {viscosity(15):.5f}; salt 1 mg/L {salt_conductivity(1):.3f} uS/cm; room {AIR}"]
    write_output(__file__, "z_answers", [w for s in out for w in textwrap.wrap(s, 76, subsequent_indent="    ")])


if __name__ == "__main__":
    main()
