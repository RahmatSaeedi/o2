"""Appendix D: every number printed in the appendix (-> companion/appD/expected/)."""
from __future__ import annotations

import math

import appD_data as D
from appD_data import C
from bookdata import write_output


def marks():
    out = [f"girth of the shell: mid-surface {math.pi * D.SURFACE['flat']:.1f}, outside {math.pi * D.SURFACE['outer']:.1f}"]
    for tag in ("N1", "N2", "N6"):
        th = D.NOZZLES[tag][2]
        a, b = (D.arc(th, D.SEAM_W1, D.SURFACE[k]) for k in ("flat", "outer"))
        wrong = D.angle_if_marked(a, D.SEAM_W1, D.SURFACE["outer"])
        err = (wrong - th + 180) % 360 - 180
        out.append(f"{tag:<4} {th:3d} deg: flat {a:7.1f} tape outside {b:7.1f} diff {b - a:5.1f}")
        out.append(f"     flat number on the outside: {err:6.2f} deg, {abs(math.radians(err)) * 525:.1f} mm at radius 525")
    out.append(f"0.5 deg on the outside of the shell {math.radians(.5) * 483:.1f} mm")
    out.append(f"girth jacket: mid {math.pi * D.JACKET['flat']:.1f}, outside {math.pi * D.JACKET['outer']:.1f}")
    for tag, v in D.NOZZLES.items():
        half, seam = D.jacket_half(v[2])
        out.append(f"{tag:<4} {half} half: flat {D.arc(v[2], seam, D.JACKET['flat']):7.1f} tape "
                   f"{D.arc(v[2], seam, D.JACKET['outer']):7.1f} from loading edge {D.Z_LOAD - v[3]:6.0f}")
    write_output(__file__, "a_marks", out)


def fit():
    out = [f"longer jacket hole (mm), at radius {D.R_PASS:.0f}, neck cut at radius r"]
    for tag, d in (("N1", D.UPPER), ("N6", D.UPPER), ("N1", D.TURNED), ("N6", D.TURNED), ("N2", D.LOWER)):
        w, th = D.outside(tag) / 2, D.NOZZLES[tag][2]
        row = [f"{tag:<3}{d:.0f} deg beta {D.beta(th, d):.0f}"]
        for r in (640, 560, 545, 530):
            s = D.slot_extra(r, th, w, direction=d)
            row.append(f"{r}: " + ("none" if s is None else f"{s:.1f}"))
        out.append(" ".join(row))
    p = 640 * math.sin(math.radians(60)) + D.outside("N6") / 2 * math.cos(math.radians(60))
    out.append(f"N6 along 330: corner {p:.1f} from the centre line, jacket radius {D.R_PASS:.0f}")
    p = (640 + D.outside("N6") / 2) * math.cos(math.radians(45))
    gap, strip, most = D.edge_clearance(15)
    out.append(f"along 315: corners of N1, N6 {p:.1f}; edge clears the chamber by {gap:.1f}")
    out.append(f"  overlap with strips on the ring lips {strip:.1f}; largest turn {most:.1f} deg")
    write_output(__file__, "b_fit", out)


def bars():
    t, a, b, c = D.bar_travel()
    f1, f2 = D.door_force(1000), D.door_force(1000 + D.GROOVE_W)
    write_output(__file__, "c_bars", [
        f"door free at travel {D.bar_travel_least():.0f}; design travel {t:.0f}",
        f"inner end locked {a:.0f}, unlocked {b:.0f}; neighbours touch at {c:.1f}",
        f"drive radius drawn {D.HUB_R:.0f}: overlap {D.HUB_R - b:.0f}",
        f"longest bar that leaves radius 150 free {D.BAR_TIP - t - 150:.0f}",
        f"bearing pressure {D.bar_bearing():.1f} MPa",
        f"door force on 1000: {f1 / 1000:.1f} kN; on 1012.5: {f2 / 1000:.1f} kN; +{100 * (f2 / f1 - 1):.1f} %"])


def necks():
    out = ["neck  bore wall outside hole  need  wall  neck  mass kg"]
    total = 0
    for tag, v in D.NOZZLES.items():
        n, w, k = D.reinforcement(tag)
        total += D.neck_mass(tag)
        out.append(f"{tag:<4} {v[5]:5.1f} {v[6]:4.1f} {D.outside(tag):6.1f} {D.outside(tag) + 2 * C.ROOT:5.1f} {n:6.1f} "
                   f"{w:5.1f} {k:6.1f} {D.neck_mass(tag):5.2f} {'enough' if w + k >= n else 'SHORT'}")
    out.append(f"all necks {total:.1f} kg")
    n, w, k = D.reinforcement("N1", neck=8.0)
    out.append(f"DN25 neck of 8 mm: need {n:.1f}, have {w + k:.1f}")
    for tag in ("N1", "N2"):
        n, w, k = D.reinforcement(tag, wall="jacket")
        out.append(f"round hole of {tag} in the jacket: need {n:.1f}, have {w + k:.1f}")
    a, b = D.guide_weld_lengths()
    out.append(f"guide ring welds of one door: W24 {a:.0f}, W25 {b:.0f} mm, 12 pieces each")
    out.append(f"bridge stress: ring to 525 {D.bridge_with_ring(525):.0f}, ring to 520 {D.bridge_with_ring(520):.0f} MPa")
    out.append(f"bore area: N4 {math.pi * D.NOZZLES['N4'][5] ** 2 / 4:.0f}, N9 {math.pi * D.NOZZLES['N9'][5] ** 2 / 4:.0f} mm2")
    write_output(__file__, "d_necks", out)


def distances():
    write_output(__file__, "e_distances", [f"{a:<28} {b:7.1f}" for a, b in D.spacings()[:16]])


def jacket():
    pc = D.jacket_collapse()
    atm = C.d_("atmospheric_pressure") / 1000
    write_output(__file__, "f_jacket", [
        f"collapse of the corroded jacket {pc:.3f} MPa; with factor 3: {pc / 3:.3f}",
        f"atmosphere: sea level 0.101, Herat {atm:.4f} MPa: ratio {pc / atm:.2f}, at sea level {pc / 0.101325:.2f}",
        f"step 7b, outside pressure at sea level {0.39 + 0.101325 - 0.010:.3f} MPa = {(0.39 + 0.101325 - 0.010) / (0.30 + 0.101325):.2f} x design"])


def change():
    v = D.thicker_door(32.0)
    write_output(__file__, "g_change", [f"door needed at S = 100: {1000 * math.sqrt(.3 * .3 / 100) + 1:.2f}"]
                 + [f"{k:<30} {x:.1f}" for k, x in v.items()])


def bill():
    total = 0
    out = []
    for name, n, m in C.bill():
        total += n * m
        out.append(f"{name:<18} {n:3d} x {m:6.1f} = {n * m:6.1f}")
    necks_ = sum(D.neck_mass(t) for t in D.NOZZLES)
    out.append(f"{'necks':<18}  10          = {necks_:6.1f}")
    out.append(f"sum {total + necks_:.0f} kg (without necks {total:.0f})")
    write_output(__file__, "h_bill", out)


def exercises():
    a = D.arc(30, D.SEAM_W5, D.JACKET["outer"])
    t, i, o, _ = D.bar_travel(350.0)
    s45 = D.slot_extra(545, 180, 40.0)
    p = 545 * .5 + 40 * math.cos(math.radians(30))
    write_output(__file__, "i_exercises", [
        f"1 N9 on the outside of the upper half {a:.1f}, flat {D.arc(30, D.SEAM_W5, D.JACKET['flat']):.1f}",
        f"2 bar 350: inner end locked {i:.0f}, unlocked {o:.0f}",
        f"3 N2 cut at 545: p {p:.1f}, slot {s45:.1f}",
        f"4 small chamber 600 x 6, hole 90 deg: flat {D.arc(90, 0, 606):.1f}, outside {D.arc(90, 0, 612):.1f}",
        f"5 travel for 5 mm more tip: {D.bar_travel(tip=563.0)[0]:.0f}"])


if __name__ == "__main__":
    for f in (marks, fit, bars, necks, distances, jacket, change, bill, exercises):
        print(f"-- {f.__name__}")
        f()
