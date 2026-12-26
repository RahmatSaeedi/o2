"""Chapter 22, lesson on records: clocks, size, chain of digests; and the answers to the exercises.

    python companion/ch22/ch22_records.py
"""
from __future__ import annotations

import hashlib
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read, write_output  # noqa: E402
from ch22 import ch22_door as D, ch22_exposure as E, ch22_logic as G, ch22_points as P  # noqa: E402
from steam import p_sat, saturated, t_sat  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")


# [start: chain]
def chain(rows, first="cycle 1207"):
    """Each digest covers the row and the digest before it."""
    out, last = [], first
    for row in rows:
        last = hashlib.sha256(f"{last}|{row}".encode()).hexdigest()
        out.append(last)
    return out


def first_broken(rows, digests):
    """Index of the first row that no longer fits its digest, or None."""
    return next((k for k, (a, b) in enumerate(zip(chain(rows), digests)) if a != b), None)
# [end: chain]


def record_bytes(channels, step, size):
    return channels * read("design", "cycle_time") * 60 / step * size


def warm_up(t):
    """Teaching ramp of the last part of heating, minutes -> C."""
    return min(110 + 5.0 * t, 135.5)


def main():
    rows = [f"{k // 60}:{k % 60:02d} {x:.1f}" for k, x in ((180, 134.1), (195, 133.3), (210, 132.7), (225, 135.0))]
    good = chain(rows)
    forged = rows[:2] + ["3:30 134.2"] + rows[3:]
    one = record_bytes(12, 1, 16)
    loads = read("design", "cycles_today")
    lines = ["rows: " + "; ".join(rows), "digests: " + " ".join(h[:8] for h in good),
             "after the change of row 3: " + " ".join(h[:8] for h in chain(forged)),
             f"first row that does not fit: {first_broken(forged, good) + 1}",
             f"one cycle: 12 channels, 1 s, 16 bytes: {one / 1e6:.2f} MB; a year with {loads:.1f} cycles a day {one * loads * 365 / 1e9:.1f} GB",
             f"records lost with a copy every night: at most {loads:.0f} cycles a day; copy after every cycle: 1",
             f"clock: 40 s at 5 C/min = {5 * 40 / 60:.1f} C; to stay under 0.5 C: {0.5 / 5 * 60:.1f} s",
             f"holding time 240 s, two timers agree within 1 %: {0.01 * 240:.1f} s; 180 samples: {240 / 180:.2f} s"]
    write_output(__file__, "g_records", [w for x in lines for w in textwrap.wrap(x, 78, subsequent_indent="    ")])
    with open(os.path.join(DATA, "ch22-clocks.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("t,machine,monitor\n")
        for k in range(0, 85):
            t = k / 12
            fh.write(f"{t:.4f},{warm_up(t):.3f},{warm_up(max(0, t - 40 / 60)):.3f}\n")

    # worked examples and exercises
    pk, ph = read("design", "atmospheric_pressure_kabul"), read("design", "atmospheric_pressure")
    big = math.pi / 4 * 0.7 ** 2
    dead = D.dead_two(.05, .25, .1)
    out = [f"ex a: 121 C cycle, P_sat(121) {p_sat(121):.2f}; pressure 214 -> T_sat {t_sat(214):.2f}; drain 121.6: gap "
           f"{t_sat(214) - 121.6:.2f}, air {100 * P.air_from_gap(214, t_sat(214) - 121.6):.2f} %; P_sat(121.6) {p_sat(121.6):.2f}",
           f"   slope at 121: {P.slope(121):.4f} C/kPa",
           f"ex b: door 0.70 m: area {big:.4f} m2, 5 kPa {5 * big:.2f} kN, 60 C off; limit 100 N {0.1 / big:.3f} kPa",
           f"ex c: rate 0.05, 3 months, beta 0.1: one {D.dead_one(.05, .25):.3e}, two {dead:.3e}, times 0.2 -> {0.2 * dead:.2e}",
           f"   hand: {(0.9 * .05 * .25) ** 2 / 3:.3e} + {0.1 * .05 * .25 / 2:.3e}",
           f"   121 C: v_g - v_l {saturated(t=121).vg - saturated(t=121).vf:.4f}, h_fg {saturated(t=121).hfg:.1f}",
           f"self a3: T_sat(312) {t_sat(312):.2f}; gap {t_sat(312) - 134.1:.2f}; air {100 * P.air_from_gap(312, t_sat(312) - 134.1):.2f} %",
           f"1: T_sat(325) {t_sat(325):.2f}; gap to 135.4 {t_sat(325) - 135.4:.2f}; linear air "
           f"{100 * (t_sat(325) - 135.4) / .1075 / 325:.1f}; exact {100 * P.air_from_gap(325, t_sat(325) - 135.4):.2f} %; slope 136 {P.slope(136):.4f}",
           f"2: Kabul gauge for 135.5: {p_sat(135.5) - pk:.1f}; Herat {p_sat(135.5) - ph:.1f}; Herat setting in Kabul: "
           f"P {p_sat(135.5) - ph + pk:.2f}, T {t_sat(p_sat(135.5) - ph + pk):.2f}",
           f"3: evacuation 4 min: pump {60 * G.evacuation_time(150, 10, 60) / 4:.1f} m3/h; first from Kabul {G.evacuation_time(pk, 10, 60):.2f} min",
           f"5: bleed 3 kg/h: {3 / 60 / (read('design', 'chamber_volume') * E.density_slope(135)):.2f} C/min; time for 1.5 C "
           f"{1.5 / (3 / 60 / (read('design', 'chamber_volume') * E.density_slope(135))):.2f} min; for 1.03 C "
           f"{1.03 / (3 / 60 / (read('design', 'chamber_volume') * E.density_slope(135))):.2f} min",
           f"6: force at 0.5 kPa {D.force(.5) * 1000:.0f} N; gauge for 150 N {0.15 / D.door_area():.3f} kPa",
           f"   10 kPa through 2 mm gap {D.crack_time(10, .002):.2f} s",
           f"7: one more input: {len(G.STATES) * 2 ** (len(G.INPUTS) + 1)}",
           f"10: 2:25 to 6:40 = {400 - 145} s, minus {E.EQUILIBRATION:.0f} = {400 - 145 - E.EQUILIBRATION:.0f} s",
           f"8: one switch monthly {D.dead_one(.02, 1 / 12):.2e}; two yearly beta .05 {D.dead_two(.02, 1, .05):.2e}; "
           f"equal at {2 * D.dead_two(.02, 1, .05) / .02 * 365:.1f} days"]
    write_output(__file__, "m_answers", [w for x in out for w in textwrap.wrap(x, 78, subsequent_indent="    ")])


if __name__ == "__main__":
    main()
