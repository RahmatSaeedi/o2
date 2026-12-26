"""Chapter 35: numbers of the worked examples and exercises (new cases, same relations)."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import ch35_chamber as C  # noqa: E402
from bookdata import write_output  # noqa: E402


def main():
    out = ["example 1, small chamber Di 600, t 6, L 900, ring 40 + 10"]
    for s in (1.5, 3.0):
        out.append(f"  shrinkage {s}: cut {C.plate_length(600, 6, 2, s):.2f}; raw length {780 + 4 - 2 * s + 2 * (60 + 3):.1f}")
    out.append(f"  mean {C.plate_length(600, 6, 2, 2.25):.2f}; radius {(2 + .75) / 2 / math.pi:.2f}; "
               f"3 e/t at 1 mm {C.misalignment_factor(1, 6):.2f}")
    links = [0.15, 0.10, 0.10, 0.10, 0.10]
    out += ["example 2, small door", f"  worst {sum(links):.2f}, rss {math.sqrt(sum(x * x for x in links)):.3f}",
            f"  nominal needed {0.3 + sum(links) + 50 * 100 * C.ALPHA:.3f}",
            f"  turn 0.004 and 0.002 with arm 30: {0.006 * 30:.2f}; tilt 0.10, thermal {50 * 100 * C.ALPHA:.2f}",
            f"  max {1.0 + sum(links) + 0.2 + 0.18 + 0.10 + 0.08:.2f}, likely {1.0 + .25 + 0.2 + 0.18 + 0.10 + 0.08:.2f}"]
    r, t, p, pcr = 400.0, 5.0, 0.101325, 0.60
    out += ["example 3, vacuum vessel without jacket",
            f"  r 400, t 5, pcr 0.60: limit {C.allowed_deviation(p, r, t, pcr, C.S):.2f} mm; 1 % diameter {0.01 * 800 / 4:.2f}"]
    t, rm = C.thinnest()
    pc, tr = C.collapse(t), C.TR_OUT
    n = 0.101325 * rm
    out += ["exercises",
            f"1 jacket 3 mm: {3 - C.MINUS:.2f} against {C.d_('jacket_wall_required'):.3f}",
            f"2 plate Di 700 t 6: {C.plate_length(700, 6):.1f}, outside girth {math.pi * 712:.1f}",
            f"  girth 2240 gives {2240 / math.pi - 12:.1f}",
            "3 no steam in the jacket, w0 = 4:",
            f"  stress {sum(C.roundness_stress(0.101325, rm, t, 4, pc)):.1f} "
            f"limit {C.allowed_deviation(0.101325, rm, t, pc, C.S):.1f} N {n:.1f}",
            f"  growth {1 / (1 - 0.101325 / pc):.3f}, wall and bending {[round(x, 1) for x in C.roundness_stress(0.101325, rm, t, 4, pc)]}",
            f"4 door 30 with lever 25: {C.door(29, 25)['stress']:.1f} MPa",
            f"  thickness {math.sqrt(6 * (15468.75 + 1875) / 115) + 1:.2f}",
            "5 one bar removed",
            f"   share {C.F_DOOR / 11 / 1000:.2f} kN, stress {C.bar_stress(C.F_DOOR / 11):.1f}",
            f"  neighbours 1.5: {C.bar_stress(1.5 * C.F_BAR):.1f}, beam "
            f"{C.rim_on_supports(load=-1.0, missing=True)[1]:.3f} share {C.rim_on_supports(load=-1.0, missing=True)[1] * C.bar_stress(C.F_BAR):.1f}",
            f"  on 1012.5 mm: drawn bar {C.bar_stress(1.746 * C.F_BAR * 1.0125 ** 2):.1f}, "
            f"bar 50 x 30 {C.bar_stress(1.746 * C.F_BAR * 1.0125 ** 2, 50):.1f}",
            f"6 jacket 30 K: {C.jacket_line_force(30)[2]:.1f} MPa, line {sum(C.jacket_line_force(30)[:2]):.0f} N/mm",
            f"  fillet {sum(C.jacket_line_force(30)[:2]) / 2.1213:.0f} MPa",
            f"7 DN25 bore 28.6, neck 4: {[round(x) for x in C.opening(28.6, t, tr, 3, 1)]}",
            f"  neck 7: {[round(x, 1) for x in C.opening(28.6, t, tr, 6, 1)]}; least {C.neck_needed(28.6, t, tr):.2f}; neck 8: "
            f"{[round(x, 1) for x in C.opening(28.6, t, tr, 7, 1)]}",
            f"  d 80 (82), least neck {C.neck_needed(82, t, tr):.2f}, neck 18: {[round(x) for x in C.opening(82, t, tr, 17, 1)]}",
            f"  wall 10 (8.4), neck 3: {[round(x) for x in C.opening(56, 8.4, tr, 2, 1)]}, 8: {[round(x, 1) for x in C.opening(56, 8.4, tr, 7, 1)]}",
            f"8 gap with L1 61.4: {C.gap()['max'] + .4:.2f}, with 60.6 smallest {C.gap()['min'] - .4:.2f}",
            f"9 plate reading 7.46, limit {C.WALL_NOTE:g}: U 0.10 accepts from {C.WALL_NOTE + .10:.2f}, U 0.05 from {C.WALL_NOTE + .05:.2f}"]
    dt = (C.S * .85 - 11.497 / 3) / (C.jacket_line_force(1)[2])
    out.append(f"10 largest temperature difference at 0.85 x 115 MPa: {dt:.1f} K")
    write_output(__file__, "m_exercises", out)


if __name__ == "__main__":
    main()
