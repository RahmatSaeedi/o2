"""Chapter 35: every printed number, the plot data, and the values handed to chapters 36, 38 and appendix D."""
from __future__ import annotations

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import ch35_chamber as C  # noqa: E402
from bookdata import publish, write_output  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
DAY = "2026-12-25"
T_CORR, R_MEAN = C.thinnest()          # thinnest accepted wall, after corrosion
PCR = C.collapse(T_CORR)
SHRINK = (C.SHRINK_LOW + C.SHRINK_HIGH) / 2


def table(name, head, rows):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows([f"{x:.5g}" if isinstance(x, float) else x for x in r] for r in rows)


def sheets():
    """Sheet and thickness lessons."""
    need, door_need = C.WALL_NEED, C.d_("door_thickness_required")
    out = ["thickness (mm)                 needed   lower limit after the shop"]
    for name, nom, cut, req in (("chamber 8, polished 0.2", C.T, 0.2, need), ("jacket 4", C.TJ, 0.0, C.d_("jacket_wall_required")),
                                ("door from 30, 0.5 per face", 30.0, 1.0, door_need), ("door from 35, 2.5 per face", 35.0, 5.0, door_need)):
        out.append(f"{name:<28} {req:8.3f} {C.least_after_shop(nom, C.MINUS, cut):10.2f}")
    out += [f"plate length pi (Di + t)            {C.plate_length(C.DI, C.T):9.2f}",
            f"with root 2 and shrinkage {SHRINK}      {C.plate_length(C.DI, C.T, C.ROOT, SHRINK):9.2f}",
            f"diameter if cut at pi Di            {C.diameter_from_plate(C.pi * C.DI, C.T):9.2f}",
            f"jacket half shell                   {C.plate_length(C.DJ, C.TJ) / 2:9.2f}",
            f"offset 1.5 mm, wall {T_CORR:.1f}: extra factor {C.misalignment_factor(1.5, T_CORR):.3f}, "
            f"axial stress {C.P * (C.DI / 2 + C.CA) / 2 / T_CORR:.1f} MPa"]
    write_output(__file__, "a_sheets", out)


def roundness():
    m, b = C.roundness_stress(C.PEXT, R_MEAN, T_CORR, C.W0, PCR)
    lim = C.allowed_deviation(C.PEXT, R_MEAN, T_CORR, PCR, C.S)
    write_output(__file__, "d_roundness", [
        f"collapse pressure {PCR:.4f} MPa, radius {R_MEAN}, wall {T_CORR:.1f}",
        f"force per mm {C.PEXT * R_MEAN:.1f} N/mm, amplification {1 / (1 - C.PEXT / PCR):.4f}",
        f"membrane {m:.2f}, bending at w0 = {C.W0:g} mm {b:.2f}, sum {m + b:.2f} MPa", f"largest w0 {lim:.3f} mm",
        f"collapse pressure at the wall 6.263: {C.collapse(6.263):.4f} (chapter 34: {3 * C.PEXT:.4f})",
        f"stress at 1.3 times the design pressure "
        f"{sum(C.roundness_stress(1.3 * C.PEXT, R_MEAN, T_CORR, C.W0, PCR)) / C.S:.2f} S",
        f"same deviation, wall 7: {sum(C.roundness_stress(C.PEXT, 479.5, 7.0, C.W0, C.collapse(7.0))):.1f} MPa"])
    table("ch35-round.csv", ["w0", "sum", "membrane"],
          [(x / 10, sum(C.roundness_stress(C.PEXT, R_MEAN, T_CORR, x / 10, PCR)), m) for x in range(0, 41, 2)])
    return lim


def doors():
    t, lev = C.TD - C.CA, C.R_BAR - C.DG / 2
    g, rr = C.guide_ring_i(t), C.R_DOOR - C.GUIDE_B / 2
    out = [f"lever {lev}  D {C.stiffness(t):.4g} N mm  edge moment {C.P * C.DG / 4 * lev:.0f} N mm/mm",
           f"I of the bridge {g:.4g} mm4, half used; c_plate {C.stiffness(t) * 1.3 / (C.DG / 2):.4g} "
           f"c_ring {C.EM * g / 2 / rr ** 2:.4g}"]
    for name, le, gi in (("plate, lever 0", 0, 0), ("plate, lever 45", lev, 0), ("with guide ring", lev, g / 2),
                         ("whole bridge", lev, g)):
        r = C.door(t, le, gi, rr)
        out.append(f"{name:<16} slope {r['slope']:.5f} edge {r['m_edge']:7.0f} centre {r['m_centre']:6.0f} "
                   f"stress {r['stress']:6.1f} w {r['w']:.2f}")
    for share in (0.0, 0.5, 1.0):
        sl = C.door(t, lev, g * share, rr)["slope"]
        out.append(f"bridge counted {share}: its stress {C.bridge_stress(t, sl) if share else 0:.0f} MPa, slope {sl:.5f}")
    m, a, b, q = C.guide_weld(C.door(t, lev, g / 2, rr)["slope"])
    out.append(f"weld of the guide ring: moment {m:.0f} N mm/mm, {a:.0f} and {b:.0f}, together {q:.0f} N/mm")
    keep = C.GUIDE_H
    for h in (50.0, 60.0):
        C.GUIDE_H = h
        sl = C.door(t, lev, C.guide_ring_i(t) / 2, rr)["slope"]
        out.append(f"ring {h:g} high, half: {C.bridge_stress(t, sl):.0f} MPa, rim {C.rim_spring(t):.3g}, "
                   f"step {(C.S * 6000 / 20 - C.F_BAR) / C.rim_spring(t):.3f} mm")
    C.GUIDE_H = keep
    out.append(f"largest lever of the bare plate {C.largest_lever(t):.2f} mm")
    out += [f"door force {C.F_DOOR:.0f} N, bar {C.F_BAR:.0f} N, bar stress {C.bar_stress(C.F_BAR):.1f} MPa",
            f"rim I {C.rim_i(t):.4g} mm4, spring {C.rim_spring(t):.4g} N/mm",
            f"bar force at the allowable stress {C.S * 6000 / 20:.0f} N",
            f"height difference that unloads a bar {C.F_BAR / C.rim_spring(t):.4f} mm",
            f"rim free to turn: {C.rim_on_supports(raised=1.0)[0]:.2f} EI/s3, {C.rim_spring_free(t):.4g} N/mm, "
            f"idle at {C.F_BAR / C.rim_spring_free(t):.3f} mm",
            f"one bar away: neighbours {C.rim_on_supports(load=-1.0, missing=True)[1]:.3f} of their share",
            f"height difference allowed {(C.S * 6000 / 20 - C.F_BAR) / C.rim_spring(t):.4f} mm",
            f"stress in a bar 0.03 mm high {C.bar_stress(C.F_BAR + 0.03 * C.rim_spring(t)):.1f} MPa"]
    share, wide = C.rim_on_supports(load=-1.0, missing=True)[1], C.F_BAR * (C.read("revised_vessel", "door_pressure_diameter_revised") / C.DG) ** 2
    for b in (C.BAR_W, C.read("revised_vessel", "door_bar_width_revised")):
        out.append(f"on 1012.5 mm, bar {b:g} x 30: beside a lost bar {C.bar_stress(share * wide, b):.1f} MPa, "
                   f"step {(C.S * b * C.BAR_H ** 2 / 6 / 20 - wide) / C.rim_spring(t):.3f} mm")
    out.append(f"bridge with pressure to 1012.5 mm {C.bridge_stress(t, C.door(t, lev, g / 2, rr)['slope']) * 1.0125 ** 2:.0f} MPa")
    write_output(__file__, "e_door", out)
    table("ch35-door.csv", ["lever", "bare", "ring"],
          [(float(x), C.door(t, x)["stress"], C.door(t, x, g / 2, rr)["stress"]) for x in range(0, 61, 5)])


def welds():
    jt, jp, sj = C.jacket_line_force(C.DELTA_T_JACKET)
    out = [f"jacket: {sj:.1f} MPa and {jt:.1f} N/mm from {C.DELTA_T_JACKET:g} K, {jp:.1f} N/mm from steam",
           f"3 mm left: fillet throat {(jt + jp) / (0.7071 * 3):.0f} MPa, butt {(jt + jp) / 3:.1f} MPa",
           f"at {C.DELTA_T_LIMIT:g} K: butt {sum(C.jacket_line_force(C.DELTA_T_LIMIT)[:2]) / 3:.1f} MPa, limit 0.85 S = {0.85 * C.S:.2f}"]
    ls, mid, midj = C.L_IN - 150, C.pi * (C.DI + C.T), C.pi * (C.DJ + C.TJ)
    rows = [("W1", 1, ls, C.T), ("W2 W3", 2, mid, C.T), ("W4 W5", 2, ls, C.TJ), ("W6 W7", 2, midj, C.TJ)]
    total = 0
    for name, n, length, t in rows:
        a = C.v_groove_area(t)
        total += n * length * a * C.RHO / 1e9
        out.append(f"{name:<6} {n} x {length:7.0f} mm, t {t:g}, area {a:6.2f} mm2, metal {n * length * a * C.RHO / 1e9:5.2f} kg")
    out.append(f"filler metal in the four rows {total:.2f} kg")
    v = C.d_("vacuum_pump_capacity_needed") / 3600 / (C.pi / 4 * (C.NECK_ID / 1000) ** 2)
    te = C.TR_OUT
    ti = C.P * (C.DI / 2 + C.CA) / (C.S - 0.6 * C.P)
    for name, tr in (("inside", ti), ("outside", te)):
        for neck_t in (C.NECK_T, 12.0, 10.0, 3.0):
            need, wall, neck = C.opening(C.NECK_ID + 2 * C.CA, T_CORR, tr, neck_t - C.CA, 1.0)
            out.append(f"opening {name}, neck {neck_t:g}: t_r {tr:.3f}; need {need:.0f}, wall {wall:.1f}, neck {neck:.0f} "
                       f"mm2 {'enough' if wall + neck >= need else 'short'}")
    out.append(f"thinnest neck N2 {C.neck_needed(C.NECK_ID + 2 * C.CA, T_CORR, te):.2f} mm, DN25 {C.neck_needed(28.6, T_CORR, te):.2f} mm")
    out.append(f"velocity in the 54 mm neck: {v:.2f} m/s at 50.65 m3/h, {v * 80 / C.d_('vacuum_pump_capacity_needed'):.2f} at 80")
    write_output(__file__, "f_welds", out)
    return rows


def length_chain():
    out = []
    for s in (C.SHRINK_LOW, C.SHRINK_HIGH):
        raw = C.L_IN - 150 + 2 * C.ROOT - 2 * s + 2 * (C.RING_T + C.LIP + 3)
        out.append(f"shrinkage {s}: {raw:.1f} mm between raw faces, {(raw - C.L_IN) / 2:.2f} mm to machine per face")
    out.append(f"shrinkage 3.6: {(C.L_IN - 150 + 4 - 7.2 + 156 - C.L_IN) / 2:.2f} mm to machine per face")
    out.append(f"finished ring thickness {63 - (1358 - 1349) / 2} to {63 - (1353 - 1351) / 2} mm")
    out.append(f"floor behind N2: {0.01 * 235:.2f} mm, {C.water_wedge(2.35) * 1000:.0f} mL; neck 8 mm proud: {C.water_wedge(10.35):.2f} L")
    out.append(f"slope 1:100 over 800 mm {800 / 100:.0f} mm")
    out.append(f"loading-side support {510 / 800 * 2358 * 9.81 / 1000:.2f} kN")
    write_output(__file__, "g_length", out)


def gap():
    g = C.gap()
    c, rc, i, th = C.ring_roll()
    out = [f"nominal gap needed {g['need_nominal']:.3f}, thermal {g['thermal']:.3f}, smallest {g['min']:.3f}",
           f"end ring: couple {c:.4g} N mm per radian, r {rc}, I {i:.4g} mm4",
           f"end ring: turn {th:.5f}, stress {C.EM * th * 30 / 475:.0f} MPa"]
    out += [f"{k:<14} {v:7.3f}" for k, v in g["parts"].items()]
    out += [f"largest gap     {g['max']:.3f}", f"with root sum of squares {g['statistical']:.3f} (rss {g['rss']:.3f})",
            f"face not machined after welding {g['max'] + g['unmachined']:.3f}; gasket travel {C.STROKE}"]
    write_output(__file__, "i_gap", out)
    p = g["parts"]
    with open(os.path.join(DATA, "ch35-gap.csv"), "w", encoding="utf-8", newline="") as fh:
        fh.write("row,nominal,tolerances,wear,elastic,play,warp\n")
        for row, w in ((1, 0.0), (0, g["unmachined"])):
            fh.write(f"{row},{p['nominal']:.3f},{p['tolerances']:.3f},{p['wear']:.3f},{g['elastic']:.3f},{p['bar tilt'] + p['thermal']:.3f},{w:.3f}\n")
    return g


def masses():
    out, total = [], 0.0
    for name, n, m in C.bill():
        total += n * m
        out.append(f"{name:<18} {n:3d} x {m:7.1f} = {n * m:7.1f} kg")
    b = {n: k * m for n, k, m in C.bill()}
    extra = b["end ring"] + b["guide ring"] + b["locking bar"]
    out += [f"sum {total:.0f} kg; metal the energy balance of chapter 19 does not count {extra:.0f} kg",
            f"extra heat capacity {extra * C.d_('steel_heat_capacity'):.0f} kJ/K; doors {C.d_('door_heat_capacity'):.0f} kJ/K",
            f"forged blank {C.ring_blank():.0f} kg, finished ring {b['end ring'] / 2:.0f} kg",
            f"water in the chamber test {C.d_('chamber_volume') * 1000:.0f} kg"]
    write_output(__file__, "k_masses", out)
    return total, extra


def main():
    sheets(); lim = roundness(); rows = welds(); length_chain(); g = gap(); total, extra = masses()

    def rec(value, unit, note, tag="computed", source="companion/ch35/ch35_results.py"):
        return dict(value=value, unit=unit, note=note, tag=tag, source=source, retrieved=DAY)
    q = "drawing decision of chapter 35"
    publish("ch35", {
        "seal_gap_largest": rec(round(g["max"], 3), "mm", "largest gap the door gasket closes, worst case, design pressure"),
        "jacket_chamber_temperature_difference_limit": rec(C.DELTA_T_LIMIT, "K", "largest difference jacket - chamber, either sign, "
                                                           "for the weld jacket - end ring (calculated limit 46 K)", "assumed", q),
        "drain_neck_outside_diameter": rec(C.NECK_ID + 2 * C.NECK_T, "mm", "neck of nozzle N2, bore 54 mm, wall 13 mm", "assumed", q),
        "seal_travel_required": rec(C.STROKE, "mm", "travel asked from the door gasket", "assumed", q),
        "radius_deviation_allowed": rec(C.W0, "mm", f"allowed deviation of the chamber radius (calculated limit {lim:.2f})",
                                        "assumed", q),
        "end_ring_outside_diameter": rec(2 * C.R_RING, "mm", "end ring of chamber and jacket", "assumed", q),
        "end_ring_thickness": rec(C.RING_T, "mm", "end ring without lips and collar", "assumed", q),
        "chamber_shell_length": rec(C.L_IN - 150, "mm", "rolled cylinder between the lips of the end rings", "assumed", q),
        "chamber_long_seam_length": rec(rows[0][2], "mm", "W1, butt weld, 8 mm, both sides open"),
        "chamber_ring_seam_length": rec(round(rows[1][2], 1), "mm", "W2 and W3, each; butt weld, 8 mm, both sides open"),
        "jacket_ring_seam_length": rec(round(rows[3][2], 1), "mm", "W6 and W7, each; butt weld, 4 mm, on a lip"),
        "weld_root_gap": rec(C.ROOT, "mm", "root gap of the butt welds", "assumed", q),
        "weld_groove_angle": rec(60, "degree", "included angle of the V groove", "assumed", q),
        "sterilizer_vessel_mass": rec(round(total, 1), "kg", "chamber, jacket, rings, doors and bars, empty"),
        "metal_not_in_energy_balance": rec(round(extra, 1), "kg", "end rings, guide rings and bars of one sterilizer"),
    })
    doors()                       # last: it reads revised_vessel, which reads values published above


if __name__ == "__main__":
    main()
