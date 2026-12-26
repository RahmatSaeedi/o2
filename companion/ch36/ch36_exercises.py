"""Chapter 36: numbers of the worked examples and of the exercises.

    python companion/ch36/ch36_exercises.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import ch36_results as r  # noqa: E402
import ch36_weld as w  # noqa: E402


def seam(name, t, volts, amps, passes, u, gap=2, t0=100.0):
    a = w.v_area(t, gap, 60)
    d = 1.1 * a / passes
    q = w.heat_input(volts, amps, u / 60000, w.ETA)
    am = w.melted_area(w.ETA * volts * amps, u / 60000, t / 1000, t0)
    return ["%s: groove %.2f, per pass %.2f, needed melt %.2f mm2" % (name, a, d, d / .7),
            "  arc %.3f kJ/mm, melted at %.0f mm/min %.2f mm2, slowest speed at 1.5: %.0f" % (q / w.ETA / 1e6, u, am, volts * amps * 60 / 1500),
            "  900 to 480 C from 150 C: %.1f s; shrinkage per pass %.2f mm" % (w.cooling_thin(q, t / 1000, 900, 480, 150), w.shrinkage(q, t))]


def main():
    out = []
    out += seam("jacket 4 mm, 80 A 11 V, 2 passes", 4, 11, 80, 2, 75)
    out += seam("jacket 4 mm, 80 A 11 V, 3 passes", 4, 11, 80, 3, 75)
    m = lambda eta, u, t0=100: w.melted_area(eta * 880, u / 60000, .004, t0)           # noqa: E731
    out += ["  weak arc 0.70 at 75 mm/min: %.2f; at 97 mm/min: %.2f mm2; root pass from 20 C: %.2f, melting efficiency 0.16: %.2f"
            % (m(.70, 75), m(w.ETA, 97), m(w.ETA, 75, 20), .16 * w.ETA * 880 * 60 / 75 / w.E_VOL)]
    a1, a2 = w.v_area(16, 2, 60), w.double_v_area(16, 2, 60)
    out += ["16 mm: single V %.1f, double V %.1f mm2, ratio %.3f; passes of 10.15 mm2: %.1f and %.1f" % (a1, a2, a2 / a1, 1.1 * a1 / 10.15, 1.1 * a2 / 10.15),
            "16 mm: arc time 1500 mm seam: %.0f and %.0f min" % (math.ceil(1.1 * a1 / 10.15) * 1500 / 90, math.ceil(1.1 * a2 / 10.15) * 1500 / 90),
            "16 mm: shrinkage per pass %.3f mm; cooling 900-480 from 150: %.1f s, limit thickness %.1f mm" % (
                w.shrinkage(r.net(90), 16), w.cooling_thin(r.net(90), .016, 900, 480, 150), w.limit_thickness(r.net(90), 900, 480, 150) * 1000)]
    base = w.cooling_thin(r.net(90), .008, 900, 480, 150)
    f = math.sqrt(24 / base)
    u = 90 / f
    out += ["old plate: 24 s per pass -> arc %.3f kJ/mm, speed %.0f mm/min, melted %.2f mm2 of 14.50" % (1.2 * f, u, w.melted_area(1386, u / 60000, .008, 100))]
    out += ["ex1: 10 mm groove %.1f mm2, 1000 mm: wire 2.4 mm %.1f m, %.2f kg" % (w.v_area(10, 2, 60), 1.1 * w.v_area(10, 2, 60) * 1000 / 4.5239 / 1000, 1.1 * w.v_area(10, 2, 60) * 1000 * 7954e-9),
            "ex2: 130 A 11 V 15 min 1500 mm: u %.0f mm/min, arc %.3f, net %.3f kJ/mm" % (100, 130 * 11 * 60 / 100 / 1000, .77 * 130 * 11 * 60 / 100 / 1000),
            "ex3: 72 mm/min, from 150: %.1f s, five %.1f min" % (w.cooling_thin(r.net(72), .008, 900, 480, 150), w.cooling_thin(r.net(72), .008, 900, 480, 150) / 12),
            "ex4: weld B at 75 mm/min: share %.2f" % (1 - 10.15 / w.melted_area(1386, 75 / 60000, .008, 100))]
    x = w.mix(r.FILLER, r.PLATE_B, .58)
    a, b = r.eq(x)
    out += ["  Cr_eq %.2f Ni_eq %.2f FN %.1f ferrite first %s" % (a, b, w.ferrite(a, b), w.ferrite_first(a, b)),
            "ex5: 3 L box, 8 L/min to 50 ppm: %.2f changes, %.1f min; leak for 50 ppm %.2f mL/min" % (math.log(.209 / 50e-6), math.log(.209 / 50e-6) * 3 / 8, 8000 * 50e-6 / .209),
            "ex6: root 1.2 of 6 mm: %.3f" % w.root_factor(6, 1.2),
            "ex7: tilt 10 deg, 0.05 mm: path %.3f mm, %.3f" % (w.slab_path(.05, 3, 10), w.contrast(.2957, w.slab_path(.05, 3, 10))),
            "ex8: 49 pieces, 3 bad, 5 drawn without return: %.3f; formula %.3f" % (1 - math.comb(46, 5) / math.comb(49, 5), w.found(3 / 49, 5)),
            "ex9: strain 10 mm former 40: %.3f" % w.bend_strain(10, 40),
            "ex10: air for 1.6 L more: %.2f L" % (1.6 / .7938)]
    r.write_output(__file__, "j_exercises", out)


if __name__ == "__main__":
    main()
