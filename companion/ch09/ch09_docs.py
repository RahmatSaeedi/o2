"""Chapter 9: the relations behind drawings and documents.

Lengths in mm, flows in kg/h, pressure in kPa absolute. The example is invented for teaching.
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402
from ch06.ch06_flow import friction, viscosity  # noqa: E402
from steam import saturated  # noqa: E402

# ---- inputs (sources: section "data" of the chapter) -----------------------------------
STREAMS = {"S1": 44.0, "S2": 2.0, "S3": 42.0, "S4": 12.0, "S5": 300.0, "S6": 342.0}  # issue A
NODES = {"drip leg": (["S1"], ["S2", "S3"]), "sterilizer": (["S3", "S5"], ["S4", "S6"])}
OD40, OD25, ID40, ID25 = 48.3, 33.4, 40.9, 26.7
PEAK, P_BRANCH = 120.0, 400.0
GAP, GAP_TOL, GASKET, VALVE = 2.0, 1.0, 3.0, 165.0
ELBOW40, TEE40, WN40, WN25, REDUCER = 57.0, 57.0, 62.0, 56.0, 64.0
ELBOW45 = 29.0                      # from the fitting table; the pure arc would be 23.6
ROUGHNESS, RUN = 0.05, 6.5          # mm (assumed), m of branch
CORNER = (3000, 900, 50)            # reference corner of the machine in the room
X_TEE, Y_LINE = 2000.0, 1500.0
LIMITS = [("machine in the room", 1, 10.0), ("nozzle on the machine", 1, 5.0),
          ("drop pipe on its supports", 1, 10.0), ("fittings, flanges, valve", 6, 2.0),
          ("gaskets", 3, 0.5), ("weld gaps", 4, 1.0)]


# [start: residual]
def residual(streams, inlets, outlets):
    """Mass in minus mass out at one node, steady or averaged over whole cycles."""
    return sum(streams[s] for s in inlets) - sum(streams[s] for s in outlets)
# [end: residual]


def scaled_from_paper(real, scale, copy):
    """Length read with a ruler on a copy (factor `copy`) and multiplied by the printed scale."""
    return real / scale * copy * scale


def iso(x, y, z):
    """Isometric drawing: true lengths along the three axes. x right-up, y left-up, z up."""
    return (x - y) * math.cos(math.pi / 6), (x + y) * math.sin(math.pi / 6) + z


def to_room(local, origin, angle_deg):
    """Vendor coordinates -> room coordinates: rotate about the vertical, then shift."""
    a = math.radians(angle_deg)
    x, y, z = local
    return (origin[0] + x * math.cos(a) - y * math.sin(a),
            origin[1] + x * math.sin(a) + y * math.cos(a), origin[2] + z)


# [start: cut]
def cut_length(distance, parts):
    """Pipe to cut = centre-to-face distance minus everything else in the chain."""
    return distance - sum(length for _, length in parts)
# [end: cut]


CHAIN_A = [("elbow", ELBOW40), ("gap", GAP), ("gap", GAP), ("flange 40", WN40), ("gasket", GASKET)]
CHAIN_B = [("tee", TEE40), ("gap", GAP), ("flange 40", WN40), ("gasket", GASKET), ("valve", VALVE),
           ("gasket", GASKET), ("flange 40", WN40), ("gap", GAP), ("gap", GAP), ("reducer", REDUCER),
           ("gap", GAP), ("flange 25", WN25), ("gasket", GASKET)]


def worst_and_rss(limits):
    worst = sum(n * t for _, n, t in limits)
    return worst, math.sqrt(sum(n * t * t for _, n, t in limits))


def velocity(kg_h, p_abs, bore_mm):
    """Continuity: u = m v / A."""
    return kg_h / 3600 * saturated(p=p_abs).vg / (math.pi / 4 * (bore_mm / 1000) ** 2)


def drop(kg_h, p_abs, bore_mm, length_m, f=None):
    """Darcy-Weisbach, kPa: dp = f (L/d) u^2 / (2 v); f from Colebrook unless given."""
    v, d = saturated(p=p_abs).vg, bore_mm / 1000
    u = velocity(kg_h, p_abs, bore_mm)
    if f is None:
        f = friction(u * d / v / viscosity(saturated(p=p_abs).t + 273.15, 1 / v), ROUGHNESS / bore_mm)
    return f * length_m / d * u * u / (2 * v) / 1000


def stale(k, p):
    """At least one of k independent copies was not updated."""
    return 1 - (1 - p) ** k


def pairs(n):
    return n * (n - 1) // 2


def cable(length_m, area_mm2, rho=0.0175):
    """Go and return, ohm; rho in ohm mm2/m."""
    return 2 * rho * length_m / area_mm2


def loop_max(supply, transmitter_min, current):
    return (supply - transmitter_min) / current


def main():
    out = ["1. mass balance of the flow diagram, kg/h"]
    for name, (i, o) in NODES.items():
        out.append(f"   {name:12s} residual, issue A: {residual(STREAMS, i, o):7.1f}")
    out.append(f"   S6 from the balance: {STREAMS['S3'] + STREAMS['S5'] - STREAMS['S4']:.1f}")

    out += ["2. scale", f"   800 mm at 1:50 on A3: {800/50:.2f} mm; on the A4 copy "
            f"{800/50/math.sqrt(2):.2f} mm -> read as {scaled_from_paper(800, 50, 1/math.sqrt(2)):.0f} mm",
            f"   A4 / A3 side: {210/297:.4f} and {297/420:.4f}; 1/sqrt 2 = {1/math.sqrt(2):.4f}"]

    out += ["3. isometric", f"   foreshortening sqrt(2/3) = {math.sqrt(2/3):.4f}"]
    d = [2000, 1500, 0]
    out.append(f"   east 2000 north 1500: true {math.dist((0, 0, 0), d):.0f}, "
               f"on the drawing {math.hypot(*iso(*d)):.0f}")
    out.append(f"   north 1500, fall 1:100: {1500*0.01:.0f} mm; pipe {math.hypot(1500, 15):.3f}")
    out.append(f"   east 2000, fall 1:100: {2000*0.01:.0f} mm; pipe {math.hypot(2000, 20):.3f}")

    n_a = to_room((-100, 600, 1800), CORNER, 0)
    n_b = to_room((-160, 600, 1750), CORNER, 0)
    offset = (OD40 - OD25) / 2
    out += ["4. steam nozzle N1 in the room, mm", f"   A {n_a}", f"   B {n_b}",
            f"   centre of the DN 40 line above the nozzle: {offset:.2f}"]
    z_a, z_b = n_a[2], round(n_b[2] + offset)
    out.append(f"   drop from EL 3665: A {3665 - z_a:.0f}, B {3665 - z_b:.0f}")
    for name, n, chain in (("A", n_a, CHAIN_A), ("B", n_b, CHAIN_B)):
        fixed = sum(v for _, v in chain)
        out.append(f"   {name}: distance {n[0]-X_TEE:.0f} - fixed {fixed:.0f} = cut "
                   f"{cut_length(n[0]-X_TEE, chain):.0f}")
    x_b = cut_length(n_b[0] - X_TEE, CHAIN_B)
    worst, rss = worst_and_rss(LIMITS)
    out += ["5. tolerance", f"   worst case {worst:.1f}, root sum of squares {rss:.1f}",
            f"   blank {x_b + worst:.1f}; gap planned {x_b + 2*GAP:.0f}, measured 352, "
            f"cut {352 - 2*GAP:.0f}, difference {352 - x_b - 2*GAP:.0f}"]

    loose = sum(n * t for name, n, t in LIMITS) - 2 * GAP_TOL
    out.append(f"   the gap itself (without the two root gaps of the pipe): worst case {loose:.1f}")

    s = saturated(p=P_BRANCH)
    out += [f"6. steam 120 kg/h at 400 kPa abs, {s.t:.1f} C, v = {s.vg:.4f} m3/kg"]
    for name, bore in (("DN 40", ID40), ("DN 25", ID25)):
        out.append(f"   {name}: area {math.pi/4*bore**2:.0f} mm2, u = {velocity(PEAK, P_BRANCH, bore):.1f} m/s")
    out.append(f"   friction per metre, ratio (D40/D25)^5 = {(ID40/ID25)**5:.1f}")

    for flow in (PEAK, 220.0):
        for name, bore in (("DN 40", ID40), ("DN 25", ID25)):
            out.append(f"   {flow:.0f} kg/h, {name}, {RUN} m: {drop(flow, P_BRANCH, bore, RUN):.2f} kPa "
                       f"(with f = 0.025: {drop(flow, P_BRANCH, bore, RUN, 0.025):.2f})")

    r = cable(60, 0.5)
    out += [f"7. loop: cable {r:.1f} ohm; limit at 21 mA {loop_max(24, 12, 0.021):.0f} ohm",
            f"   two receivers {500 + r:.1f}, three {750 + r:.1f}; "
            f"voltage left with three {24 - 0.021*(750 + r):.1f} V",
            f"   with three the current stops at {1000*12/(750 + r):.1f} mA = "
            f"{100*(1000*12/(750 + r) - 4)/16:.0f} % of the range"]
    out += [f"8. stale copies: k=6, p=0.1: {stale(6, 0.1):.3f}; k=2: {stale(2, 0.1):.2f}; "
            f"k=6, p=0.02: {stale(6, 0.02):.3f}", f"   pairs of 6 parties: {pairs(6)}"]
    out += ["9. worked examples and exercises"]
    ex = to_room((-160, 300, 900), (3500, 1000, 50), 90)
    out.append(f"   nozzle turned 90 deg: ({ex[0]:.0f}, {ex[1]:.0f}, {ex[2]:.0f})")
    back = to_room((-160, 600, 1750), CORNER, 180)
    out.append(f"   turned 180 deg, corner fixed: ({back[0]:.0f}, {back[1]:.0f}); "
               f"body fixed: " + "(%.0f, %.0f)" % to_room((-160, 600, 0), (3900, 2300, 50), 180)[:2])
    out.append(f"   45 deg elbow DN 40: pure arc 57 tan 22.5 = {57*math.tan(math.pi/8):.1f}, table {ELBOW45:.0f}")
    for h in (300, 320):
        out.append(f"   offset {h} at 45 deg: travel {h*math.sqrt(2):.1f}, cut "
                   f"{h*math.sqrt(2) - 2*ELBOW45 - 2*GAP:.1f}")
    out.append(f"   220 kg/h DN 40: {velocity(220, 400, ID40):.1f} m/s, DN 25: {velocity(220, 400, ID25):.1f}")
    out.append(f"   stale k=4, p=0.05: {stale(4, 0.05):.3f}; pairs of 8: {pairs(8)}")
    out.append(f"   cable 150 m, 0.5 mm2: {cable(150, 0.5):.1f} ohm")
    write_output(__file__, "ch09_docs", out)
    with open(os.path.join(ROOT, "diagrams", "data", "ch09-stale.csv"), "w", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["k", "p02", "p05", "p10"])
        for k in range(1, 13):
            w.writerow([k] + [f"{100*stale(k, p):.2f}" for p in (0.02, 0.05, 0.10)])


if __name__ == "__main__":
    main()
