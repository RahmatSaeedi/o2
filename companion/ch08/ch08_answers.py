"""Chapter 8: numbers of the worked examples, self-tests and exercises.

    python companion/ch08/ch08_answers.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import ch08_logic as G  # noqa: E402
import ch08_loop as L  # noqa: E402
import ch08_measure as M  # noqa: E402
from bookdata import constant, write_output  # noqa: E402
from steam import liquid, t_sat  # noqa: E402


L_U2 = 2 * M.combined(M.CALIBRATED)[1]


def main() -> None:
    g = constant("standard_gravity")
    p = M.scale(11.2, 0, 1000)
    column = g * 3 / liquid(101.325, 20).v / 1000
    each, u = M.combined([("spec", 2.5, "rect"), ("card", 1000 / 3276.8 / 2, "rect"), ("scatter", 1.0, "s")])
    out = [f"ex 1: {p:.1f} kPa, column {column:.2f}, line {p - column:.1f};"
           f" u {' '.join(f'{v:.3f}' for _, v in each)}", f"  combined {u:.2f}, 2u {2 * u:.1f} kPa"]
    c, loss, q, th = 500 * 4.18, 1.0, 10.0, 60.0
    up, down = (q - loss) / c, loss / c
    dp, dm = .5 + up * th, .5 + down * th
    out += [f"ex 2: C {c:.0f} kJ/K, up {up:.5f}, down {down:.5f} C/s; rise {dp:.2f}, dip {dm:.2f} C",
            f"  heating {(dp + dm) / up:.0f} s, cooling {(dp + dm) / down:.0f} s, both {(dp + dm) * (1 / up + 1 / down) / 60:.0f} min"]
    k = q / c
    kc, qb = 1 / (2 * k * th), 2 / 60 * 4.18 * 40
    out += [f"ex 3: k' {k:.5f}, Kc {kc:.2f}, tau_I {8 * th:.0f} s, load {qb:.2f} kW ({100 * qb / q:.0f} %),"
            f" P offset {qb / (kc * q + loss / 35):.2f} C"]
    r = L.rates()
    s = M.slope(121.1)
    r1 = M.resistance(121.1)
    out += [f"self b: Pt1000 {1 / M.slope(134, 1000):.2f} C; 134 C on 50-150: {M.current(134, 50, 150):.2f} mA"
            f" read as {M.scale(M.current(134, 50, 150), 0, 200):.0f}",
            f"self f: up {(3 - 1.635) / L.C:.4f}, rise {.2 + 30 * (3 - 1.635) / L.C:.2f}, spare with steam {3 - 1.635 - L.LOAD:.3f} kW",
            f"self g: Kc {1 / (2 * L.QMAX / L.C * 40):.3f}, offset {L.LOAD / (L.QMAX / (2 * L.QMAX / L.C * 40) + L.UA):.2f} C",
            f"exercise 1: R(121.1) {r1:.2f}; reads {r1 + .76:.2f} -> {M.temperature(r1 + .76):.1f} C, slope {s:.4f}",
            f"exercise 2: 12.11 mA -> {M.scale(12.11, 0, 600):.1f} kPa, T_sat {t_sat(M.scale(12.11, 0, 600)):.1f} C;"
            f" 3.5 mA -> {M.scale(3.5, 0, 600):.1f}"]
    rho = 1 / liquid(101.325, 60).v
    d = rho * g * 1.2 / 1000
    out += [f"exercise 4: rho {rho:.1f}, dp {d:.2f} kPa, shown {M.level(d, 1 / liquid(101.325, 20).v):.3f} m",
            f"exercise 6: dip {.2 + 15 * r['down_open']:.2f}, rise {.2 + 15 * r['up_shut']:.2f},"
            f" width {2 * L_U2 + .4 + 15 * (r['down_open'] + r['up_shut']):.2f} C"]
    w5 = L.onoff_worst(5.0)
    out += [f"  step by step: steady {2 * L_U2 + L.onoff_cycle(L.LOAD, 5.0)[0] + L.onoff_cycle(0.0, 5.0)[1]:.2f},"
            f" valve at the worst moment {2 * L_U2 + sum(w5):.2f} C"]
    q8 = G.dead_share(.04, .5)
    p1 = .5 * math.erfc(1 / math.sqrt(2))
    out += [f"exercise 8: q {q8:.4f}, separate {.2 * q8:.4f}, shared {.2 * q8 + .01:.4f}, ratio {(.2 * q8 + .01) / .2 / q8:.0f}",
            f"exercise 9: p {p1:.3f}, per hour {3600 * p1 * (1 - p1):.0f}",
            f"exercise 10: card share with 16 bits {200 / 52428.8 / math.sqrt(12):.4f}"]
    import textwrap
    write_output(__file__, "z_answers", [x for line in out for x in textwrap.wrap(line, 78, subsequent_indent="    ")])


if __name__ == "__main__":
    main()
