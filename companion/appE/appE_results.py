"""Appendix E: every number of the text and the data of the figure.

    python companion/appE/appE_results.py
"""
from __future__ import annotations

import os
import sys
import textwrap
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import appE_documents as E  # noqa: E402
from bookdata import read, write_output as store  # noqa: E402


def write_output(program, name, lines):
    """Fold long lines, then store."""
    store(program, name, [x for s in lines for x in textwrap.wrap(s, 78, subsequent_indent="    ")])


DATA = os.path.join(HERE, "..", "..", "diagrams", "data")

# Invented record of W1 (1200 mm): volts, amps, seconds of arc time, mm of wire, C before the pass
W1 = [("root", 11.0, 110, 958, 1985, 21, 45), ("fill", 12.0, 150, 803, 2700, 92, 60),
      ("fill", 12.1, 149, 812, 2690, 128, None), ("fill", 12.0, 151, 684, 2695, 141, None),
      ("fill", 12.0, 150, 795, 2705, 147, None), ("fill", 12.0, 150, 806, 2690, 149, None),
      ("back", 11.0, 110, 962, 1980, 34, None)]
KEYS = ("kind", "volts", "amps", "seconds", "wire", "before", "o2")


def main() -> None:
    reg = E.register()
    out = []
    for s in reg:
        n = ",".join(str(x) for x in s.numbers) if len(s.numbers) < 6 else f"{s.numbers[0]}-{s.numbers[-1]}"
        size = f"{s.length:7.1f}" if s.length else "   open"
        out.append(f"W{n:<15}{s.what:<29}{s.kind:<16}{s.t:g} {size} {s.wps}")
    known = [(s.length, len(s.numbers)) for s in reg if s.length and s.step]
    out.append("columns: thickness mm, length of each seam mm")
    out.append(f"grooves W1-W7: {sum(a * b for a, b in known[:4]):.0f} mm; W8-W13: "
               f"{sum(a * b for a, b in known[4:]):.0f} mm; count {sum(len(s.numbers) for s in reg)}")
    out.append(f"pressure boundary of the chamber, W1-W3 and W8-W13: {sum(a * b for a, b in known[:2] + known[4:]):.0f} mm")
    write_output(__file__, "a_register", out)

    out = []
    for t in (3, 4, 6, 8, 10, 12):
        lo, hi = E.thickness_range(t)
        out.append(f"coupon {t} mm covers {lo:.1f} to {hi:g} mm")
    a, b, c = (E.BOTH, 8), (E.OPEN, 8), (E.BACKED, 4)
    for name, sets in (("A both 8", [a]), ("B open 8", [b]), ("C strip 4", [c]), ("A and C", [a, c]),
                       ("open 3", [(E.OPEN, 3)]), ("open 4", [(E.OPEN, 4)])):
        got = E.covered(sets)
        out.append(f"{name:<10} {len(got):2d} of 27, missing {[n for n in range(1, 28) if n not in got]}")
    for strict in (True, False):
        got = E.covered([a], strict)
        out.append(f"A, {'careful' if strict else 'wide'} reading: {len(got)} of 27 numbers, {E.seams(got)} of {E.seams(range(1, 28))} seams")
    out.append(f"torch gas: 5 ft3/h = {E.TORCH_GAS:.2f} L/min, larger than 10 % below {10 * E.TORCH_GAS:.1f} L/min")
    write_output(__file__, "b_coverage", out)

    lo, hi = E.power_window(E.SPEED_LOW)[1], E.power_window(E.SPEED_HIGH)
    out = [f"arc energy: root {E.arc_energy(11, 110, 75):.3f}, fill {E.arc_energy(12, 150, 90):.3f}, "
           f"at 75: {E.arc_energy(12, 150, 75):.3f}, at 95: {E.arc_energy(12, 150, 95):.3f} kJ/mm",
           f"weakest arc energy {E.Q_WEAK:.3f}; power over the speed range: least {hi[0]:.0f}, most {lo:.0f} W",
           f"if the model is 1.6 times too good: needed {E.energy_if_model_too_good():.2f} kJ/mm, at 1800 W {60 * 1.8 / E.energy_if_model_too_good():.0f} mm/min",
           f"nominal {12 * 150} W; at 12 V: {hi[0] / 12:.1f} to {lo / 12:.1f} A",
           f"13 V 160 A at 75: {E.arc_energy(13, 160, 75):.3f}; at 90: {E.arc_energy(13, 160, 90):.3f}",
           f"1200 mm: {E.pass_time(1200, 95):.2f} to {E.pass_time(1200, 75):.2f}, at 90 {E.pass_time(1200, 90):.2f} min",
           f"3009.6 mm: {E.pass_time(3009.6, 95):.1f} to {E.pass_time(3009.6, 75):.1f}, at 90 {E.pass_time(3009.6, 90):.1f} min",
           f"150 mm: {E.pass_time(150, 95) * 60:.0f} to {E.pass_time(150, 75) * 60:.0f} s",
           f"wire per 1200 mm: root {7.5 * 1200 / 4.5239:.0f}, fill {10.15 * 1200 / 4.5239:.0f} mm"]
    write_output(__file__, "c_limits", out)
    with open(os.path.join(DATA, "appE-limits.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("u,least,most\n")
        for u in range(65, 106):
            a_, b_ = E.power_window(u)
            fh.write(f"{u},{a_:.1f},{b_:.1f}\n")

    out, total = [], 0.0
    for k, row in enumerate(W1, 1):
        p = dict(zip(KEYS, row))
        u, q, f, bad = E.check_pass(p, 1200)
        total += f if p["kind"] != "back" else 0
        out.append(f"{k} {p['kind']} {p['seconds'] / 60:5.2f} min u {u:5.1f} q {q:.3f} filler {f:5.2f} {'; '.join(bad) or 'inside'}")
    out.append(f"filler of passes 1 to 6: {total:.2f} mm2, groove 52.95 (chapter 35), with 10 % 58.25")
    u4 = 1200 / (684 / 60)
    out.append(f"pass 4: u {u4:.2f}, ratio to 95 {u4 / 95:.3f}; allowed at least {1200 / 95 * 60:.0f} s; got 684 s")
    p3 = {"kind": "fill", "volts": 12.4, "amps": 156, "seconds": 955, "wire": 2700, "before": 163, "o2": None}
    out.append(f"exercise: {E.check_pass(p3, 1200)}")
    with open(os.path.join(DATA, "appE-pass4.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"u,power\n{u4:.1f},{W1[3][1] * W1[3][2]:.0f}\n")
    write_output(__file__, "d_record", out[:-1] + [
        f"exercise: u {E.check_pass(p3, 1200)[0]:.1f}, q {E.check_pass(p3, 1200)[1]:.3f}", *E.check_pass(p3, 1200)[3]])

    ring = read("ch35", "chamber_ring_seam_length")
    out = []
    for ov in (0, 10, 20):
        n = E.films_line(1200, 150, ov), E.films_ring(ring, 150, ov)
        out.append(f"overlap {ov}: W1 {n[0]}, W2 {n[1]}, W3 {n[1]}, sum {n[0] + 2 * n[1]}")
    out.append(f"jacket, overlap 10: W4 {E.films_line(1200, 150, 10)}, W6 {E.films_ring(read('ch35', 'jacket_ring_seam_length'), 150, 10)}")
    out.append(f"test plate: chamber seams {1200 + 2 * ring:.0f} mm, one set per {50 * 0.3048:.2f} m")
    out.append(f"group of indications, t 8: within 12 t = {12 * 8} mm the sum is at most 8 mm")
    write_output(__file__, "e_films", out)

    out = [f"pieces {len(E.CUTS)}, cuts {len(E.CUTS) - 1}: {E.coupon_length(E.CUTS):.0f} mm of 300",
           f"with spares: {E.coupon_length(E.CUTS + E.SPARE):.0f} mm",
           f"400 mm: pass {400 / 90 * 60:.0f} s, wait {534 - 400 / 90 * 60:.0f} s; 300 mm: {300 / 90 * 60:.0f} s, wait {534 - 200} s",
           f"tensile 25 x 8: 104 kN -> {E.tensile_strength(104e3, 25, 8):.0f} MPa; 94 kN -> {E.tensile_strength(94e3, 25, 8):.0f}",
           f"least force for 485: {485 * 200 / 1000:.1f} kN; 95 %: {.95 * 485:.0f} MPa, {.95 * 97:.1f} kN",
           f"macro limits: 1/32 in = {25.4 / 32:.2f} mm, 10 % of 8 = 0.8 mm; bend opening 1/8 in = {25.4 / 8:.1f} mm"]
    write_output(__file__, "f_coupon", out)

    covers, doors = read("ch36", "water_test_pumped_volume"), read("ch36", "water_test_pumped_volume_with_doors")
    write_output(__file__, "i_water", [f"water pumped to 0.39 MPa: covers {covers:.3f} L, real doors {doors:.3f} L",
                                       f"0.157 L less water per K: pressure falls {0.39 * 0.1574 / covers:.2f} and {0.39 * 0.1574 / doors:.3f} MPa"])

    used = [date(2026, 1, 20), date(2026, 3, 14), date(2026, 4, 2), date(2026, 8, 9)]
    on = date(2026, 9, 1)
    write_output(__file__, "g_welder", [f"{m} months: lapsed on {E.lapsed(used, m, on)}" for m in (3, 6)]
                 + [f"calendar quarters: one missed: {E.quarter_missed(used, on)}"]
                 + [f"dates {[str(d) for d in used]}, asked on {on}"])

    w = read("ch35", "jacket_ring_seam_length")
    out = [f"1: 6 mm open: {E.thickness_range(6)}; both: {E.covers(E.OPEN, 6, E.BOTH, 8)}, 14 mm: {E.covers(E.OPEN, 6, E.OPEN, 14)}",
           f"2: 155 A 12.2 V: {155 * 12.2:.0f} W; at 75 {E.arc_energy(12.2, 155, 75):.3f}, slowest {60 * 155 * 12.2 / 1500:.1f}; at 95 {E.arc_energy(12.2, 155, 95):.3f}",
           f"3: W6 films, overlap 10: {E.films_ring(w, 150, 10)}",
           f"4: lapsed 3 months from 2026-05-31: {E.add_months(date(2026, 5, 31), 3)}",
           f"5: filler W24, leg 5 both sides, one door: {sum(E.guide_weld_lengths()) * 12.5 * 7.954e-6:.2f} kg",
           f"8: 6 months from 2026-05-31: {E.add_months(date(2026, 5, 31), 6)}",
           f"3b: speed 75-85: {E.power_window(85)[0]:.0f} to {E.power_window(75)[1]:.0f} W, width ratio "
           f"{(E.power_window(75)[1] - E.power_window(85)[0]) / (E.power_window(75)[1] - E.power_window(95)[0]):.2f}",
           f"5b: W4 pass, 1680 mm of wire: {E.pi * 1.2 ** 2 * 1680 / 1200:.2f} mm2; three {E.pi * 1.44 * 1.4 * 3:.1f}, need {17.24 * 1.1:.1f}",
           f"6: indications 3+4+2 = 9 mm in 96 mm, limit 8"]
    write_output(__file__, "h_exercises", out)


if __name__ == "__main__":
    main()
