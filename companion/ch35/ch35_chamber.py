"""Chapter 35: the relations behind the fabrication drawings of the chamber.

Lengths in mm, forces in N, pressure and stress in MPa (N/mm2). The pressure design (diameters, walls,
door plate, number of bars) belongs to chapter 34 and is read by name; what the drawings add stands
under "drawing decisions". Teaching example: nothing here approves a pressure vessel.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "revised_vessel"))
from bookdata import constant, read  # noqa: E402
import revised_vessel  # noqa: E402

pi = math.pi


def d_(key):
    return read("design", key)


# ---- from chapter 34 (companion/design) -------------------------------------------------
P, PEXT = d_("chamber_design_pressure"), d_("chamber_design_external_pressure")
S, EM, NU = d_("chamber_allowable_stress"), d_("chamber_elastic_modulus"), 0.3
DI, L_IN, T, CA = (d_("chamber_" + k) for k in ("inside_diameter", "inside_length", "wall_nominal", "corrosion_allowance"))
DJ, TJ = d_("jacket_inside_diameter"), d_("jacket_wall_nominal")
DG, TD, NB = d_("door_gasket_diameter"), d_("door_thickness_nominal"), d_("door_locking_bars")
RHO = d_("steel_density")
ALPHA = constant("thermal_expansion_austenitic_steel")
# revised value: wall under outside pressure with yielding counted (chapter 34); elastic only it was 6.263 + 1
# (the function, not the published value: revised_vessel.py reads values that chapter 35 publishes)
WALL_NEED = float(f"{revised_vessel.wall(revised_vessel.YIELD_150) + CA:.4g}")
TR_OUT = WALL_NEED - CA

# ---- drawing decisions of this chapter (assumed; checked below) --------------------------
MINUS = 0.3                       # mm, lower deviation of quarto plate, class B
R_BAR, BAR_W, BAR_H, BAR_L = 545.0, 40.0, 30.0, 400.0      # load circle and section of a locking bar
R_DOOR, GUIDE_B, GUIDE_H, SLOT_H, SLOT_W = 525.0, 60.0, 50.0, 31.0, 41.0   # slot height 31 +0/-0.2
R_RING, RING_T, LIP, COLLAR_B, COLLAR_L, L1 = 560.0, 60.0, 15.0, 30.0, 90.0, 61.0
WINDOW_W, WINDOW_H = 42.0, 33.0
ROOT, SHRINK_LOW, SHRINK_HIGH = 2.0, 1.5, 3.0              # root gap; shrinkage of one butt weld
STROKE = 3.0                      # mm, travel asked from the gasket
W0 = 1.9                          # mm, allowed deviation of the chamber radius
WALL_NOTE = 7.4                   # mm, least wall that sheet 2 accepts after polishing; the first value 7.3 came from 7.263
DELTA_T_JACKET = 50.0             # K, first assumption for the difference jacket - chamber
DELTA_T_LIMIT = 45.0              # K, limit sent to the control chapter
NECK_ID, NECK_T = 54.0, 13.0      # largest nozzle


# ---- lesson a: thickness ----------------------------------------------------------------
def least_after_shop(nominal, minus, removed):
    """Thickness that can remain when the plate comes at its lower limit."""
    return nominal - minus - removed


# ---- lesson c: plate rolled to a cylinder -----------------------------------------------
def plate_length(di, t, root=0.0, shrink=0.0):
    """Cut length: the mid-surface keeps its length; the seam gives `root` and takes `shrink`."""
    return pi * (di + t) - root + shrink


def diameter_from_plate(length, t, root=0.0, shrink=0.0):
    return (length + root - shrink) / pi - t


def misalignment_factor(e, t):
    """Extra bending stress / membrane stress at a butt weld with offset e: 3 e/t."""
    return 3 * e / t


# ---- lesson d: roundness ----------------------------------------------------------------
def roundness_stress(p, r, t, w0, pcr):
    """(membrane, bending) stress of a ring of radius r with radial deviation w0 under outside pressure."""
    n = p * r
    return n / t, 6 * n * w0 / (1 - p / pcr) / t ** 2


def collapse(t):
    """Collapse pressure of the round shell of chapter 34 (1.589 MPa at 7 mm), scaled with t^2.5 (short shell)."""
    ref = d_("chamber_buckling_safety_factor") * d_("chamber_allowed_external_pressure")
    return ref * (t / (T - CA)) ** 2.5


def thinnest():
    """(wall, mean radius) of the thinnest shell that sheet 2 accepts, at the end of its life."""
    t = WALL_NOTE - CA
    return t, DI / 2 + CA + t / 2


def allowed_deviation(p, r, t, pcr, s):
    return (s - p * r / t) * t ** 2 * (1 - p / pcr) / (6 * p * r)


# ---- lesson e: door -------------------------------------------------------------------
def stiffness(t):
    return EM * t ** 3 / (12 * (1 - NU ** 2))


def door(t, lever, ring_i=0.0, r_ring=1.0):
    """Round plate, pressure inside radius a = DG/2, reaction at a + lever, ring of second moment ring_i.

    Returns edge slope, moment that enters the plate edge (N mm/mm), centre moment, stress, centre deflection.
    """
    a, dd = DG / 2, stiffness(t)
    slope_p = P * a ** 3 / (8 * dd * (1 + NU))
    c_plate, c_ring = dd * (1 + NU) / a, EM * ring_i / r_ring ** 2
    m0 = P * a / 2 * lever
    slope = (m0 + c_plate * slope_p) / (c_plate + c_ring)
    m_edge = m0 - c_ring * slope
    m_centre = (3 + NU) * P * a ** 2 / 16 + m_edge
    w = (5 + NU) / (64 * (1 + NU)) * P * a ** 4 / dd + m_edge * a ** 2 / (2 * dd * (1 + NU))
    return {"slope": slope, "m0": m0, "m_edge": m_edge, "m_centre": m_centre,
            "stress": 6 * max(abs(m_centre), abs(m_edge)) / t ** 2, "w": w}


def largest_lever(t):
    """Lever at which a plate alone reaches the allowable stress at its centre."""
    a = DG / 2
    return (S * t ** 2 / 6 - (3 + NU) * P * a ** 2 / 16) / (P * a / 2)


def guide_ring_i(t):
    """Second moment of the unbroken bridge of the guide ring about the mid-plane of the plate."""
    y1, y2 = t / 2 + SLOT_H, t / 2 + GUIDE_H
    return GUIDE_B * (y2 ** 3 - y1 ** 3) / 3


def bridge_stress(t, slope):
    """Hoop stress at the outer face of the bridge: E y phi / r."""
    return EM * (t / 2 + GUIDE_H) * slope / (R_DOOR - GUIDE_B / 2)


# ---- lesson f: twelve bars ----------------------------------------------------------------
F_DOOR = P * pi * DG ** 2 / 4
F_BAR = F_DOOR / NB


def bar_stress(force, width=BAR_W):
    return force * (R_BAR - R_DOOR) / (width * BAR_H ** 2 / 6)


def rim_i(t):
    """Door rim (plate strip + bridge) bending between the bars, about its own centroid."""
    a1, a2 = GUIDE_B * t, GUIDE_B * (GUIDE_H - SLOT_H)
    y2 = t / 2 + (SLOT_H + GUIDE_H) / 2
    c = a2 * y2 / (a1 + a2)
    return (GUIDE_B * t ** 3 / 12 + a1 * c ** 2 + GUIDE_B * (GUIDE_H - SLOT_H) ** 3 / 12 + a2 * (y2 - c) ** 2)


def rim_spring(t):
    """Force per mm to move the rim at one bar while the two neighbours hold: 192 E I/(2 s)^3."""
    s = 2 * pi * R_DOOR / NB
    return 192 * EM * rim_i(t) / (2 * s) ** 3


def solve(a, b):
    """Gauss elimination with pivoting for a small dense system."""
    n, m = len(b), [row[:] + [v] for row, v in zip(a, b)]
    for i in range(n):
        k = max(range(i, n), key=lambda j: abs(m[j][i]))
        m[i], m[k] = m[k], m[i]
        for j in range(i + 1, n):
            f = m[j][i] / m[i][i]
            for c in range(i, n + 1):
                m[j][c] -= f * m[i][c]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (m[i][n] - sum(m[i][c] * x[c] for c in range(i + 1, n))) / m[i][i]
    return x


def rim_on_supports(raised=0.0, load=0.0, missing=False, n=12):
    """Closed beam over n equal spans with E I = s = 1. Reactions of the supports.

    raised: displacement of support 0; load: uniform line load; missing: support 0 taken away.
    """
    size = 2 * n
    k, f = [[0.0] * size for _ in range(size)], [0.0] * size
    ke = [[12, 6, -12, 6], [6, 4, -6, 2], [-12, -6, 12, -6], [6, 2, -6, 4]]
    fe = [load / 2, load / 12, load / 2, -load / 12]
    for e in range(n):
        j = (e + 1) % n
        dof = [2 * e, 2 * e + 1, 2 * j, 2 * j + 1]
        for a in range(4):
            f[dof[a]] += fe[a]
            for b in range(4):
                k[dof[a]][dof[b]] += ke[a][b]
    free = [2 * i + 1 for i in range(n)] + ([0] if missing else [])
    u = [0.0] * size
    u[0] = 0.0 if missing else raised
    fixed = [i for i in range(size) if i not in free]
    x = solve([[k[i][j] for j in free] for i in free], [f[i] - sum(k[i][j] * u[j] for j in fixed) for i in free])
    for i, v in zip(free, x):
        u[i] = v
    return [sum(k[2 * i][j] * u[j] for j in range(size)) - f[2 * i] for i in range(n)]


def rim_spring_free(t):
    """Same as rim_spring, but the rim turns freely over every support: about 14.4 E I/s^3 instead of 24."""
    s = 2 * pi * R_DOOR / NB
    return rim_on_supports(raised=1.0)[0] * EM * rim_i(t) / s ** 3


def between_bars(t):
    s = 2 * pi * R_DOOR / NB
    return F_DOOR / (2 * pi * R_DOOR) * s ** 4 / (384 * EM * rim_i(t))


# ---- lesson f: joint between jacket and end ring -------------------------------------------
def jacket_line_force(dt):
    """(N per mm from the temperature difference, N per mm from the steam in the jacket, jacket stress); corroded walls."""
    tc, tj = T - CA, TJ - CA
    ac, aj = pi * (DI + 2 * CA + tc) * tc, pi * (DJ + 2 * CA + tj) * tj
    sj = EM * ALPHA * dt * ac / (ac + aj)
    r_in, r_out = DI / 2 + T, DJ / 2
    return sj * tj, P * (r_out ** 2 - r_in ** 2) / (DJ + TJ), sj


def v_groove_area(t, root=ROOT, angle=60.0):
    return root * t + t ** 2 * math.tan(math.radians(angle / 2))


# ---- lesson h: opening -------------------------------------------------------------------
def opening(d, t, tr, tn, factor):
    """(needed, spare in the wall, spare in the neck) in mm2; t, tn without the corrosion allowance."""
    height = 2.5 * min(t, tn)
    return factor * d * tr, (t - tr) * d, 2 * tn * height


def neck_needed(d, t, tr):
    """Thickness of the neck, corrosion allowance included, that closes the balance; d is the corroded bore."""
    rest = d * tr - d * (t - tr)
    tn = rest / (5 * t)                      # neck thicker than the wall: height 2.5 t
    return CA + (tn if tn >= t else math.sqrt(rest / 5))


def guide_weld(slope):
    """Line force (N/mm) of each of the two fillet welds of the guide ring: moment as a couple, hoop force as a pull."""
    t, r = TD - CA, R_DOOR - GUIDE_B / 2
    y1, y2 = t / 2 + SLOT_H, t / 2 + GUIDE_H
    moment = EM * guide_ring_i(t) / 2 / r ** 2 * slope
    pull = EM * slope / r ** 2 * GUIDE_B * (y2 ** 2 - y1 ** 2) / 2 / 2
    return moment, moment / GUIDE_B, pull / 2, math.hypot(moment / GUIDE_B, pull / 2)


# ---- floor: water that stays ----------------------------------------------------------------
def water_wedge(depth, slope=0.01):
    """Litres in a wedge on the floor of a cylinder, `depth` mm at its deep end (segment area 4/3 sqrt(2 r) h^1.5)."""
    return 4 / 3 * math.sqrt(DI) * 2 / 5 * depth ** 2.5 / slope / 1e6


# ---- end ring ----------------------------------------------------------------------------
def ring_roll():
    """Rotation of the end ring by the couple bars - shell; ring 60 mm thick alone (no collar, no shell)."""
    r_shell, r_seal = (DI + T) / 2, DG / 2
    f_face = P * pi * (r_seal ** 2 - (DI / 2) ** 2)
    f_shell = F_DOOR - f_face
    couple = (F_DOOR * R_BAR - f_shell * r_shell - f_face * (r_seal + DI / 2) / 2) / (2 * pi)   # per radian
    rc, i = (DI / 2 + R_RING) / 2, (R_RING - DI / 2) * RING_T ** 3 / 12
    return couple, rc, i, couple * rc / (EM * i)


# ---- lesson i: gap that the gasket closes --------------------------------------------------
LINKS = [("window face of the ring", 1, 0.1), ("door plate", -1, 0.1), ("locking bar", -1, 0.1),
         ("flatness of the ring face", 1, 0.1), ("flatness of the door face", 1, 0.1)]
FREE, THERMAL_DT, WEAR = 0.3, 100.0, 0.2


def gap():
    half = R_BAR - DG / 2
    worst = sum(t for _, _, t in LINKS)
    rss = math.sqrt(sum(t * t for _, _, t in LINKS))
    nominal = L1 - TD - BAR_H
    thermal = ALPHA * THERMAL_DT * (TD + BAR_H)
    g = guide_ring_i(TD - CA) / 2                # half of the bridge counted: slots make it softer
    tilt = (SLOT_H - (BAR_H - 0.1)) * (R_BAR - R_DOOR) / GUIDE_B     # thinnest bar turns in its slot about the door edge
    parts = {"nominal": nominal, "tolerances": worst, "wear": WEAR,
             "door slope": door(TD - CA, half, g, R_DOOR - GUIDE_B / 2)["slope"] * half,
             "ring roll": ring_roll()[3] * half, "between bars": between_bars(TD - CA),
             "bar tilt": tilt, "thermal": thermal}
    return {"need_nominal": FREE + worst + thermal, "worst": worst, "rss": rss, "thermal": thermal,
            "parts": parts, "max": sum(parts.values()), "min": nominal - worst - thermal,
            "elastic": parts["door slope"] + parts["ring roll"] + parts["between bars"],
            "statistical": nominal + rss + sum(v for k, v in parts.items() if k not in ("nominal", "tolerances")),
            "unmachined": SHRINK_HIGH - SHRINK_LOW}


# ---- masses --------------------------------------------------------------------------------
def tube(ro, ri, length):
    return RHO * pi * (ro ** 2 - ri ** 2) * length / 1e9


def bill():
    """[(item, number, mass of one in kg)]"""
    ri = DI / 2
    ls = L_IN - 2 * (RING_T + LIP)
    ring = (tube(R_RING, ri, RING_T) + tube(ri + T, ri, LIP) + tube(DJ / 2 + TJ, DJ / 2, LIP)
            + tube(R_RING, R_RING - COLLAR_B, COLLAR_L) - NB * RHO * WINDOW_W * WINDOW_H * COLLAR_B / 1e9
            - tube(DG / 2 + 6.25, DG / 2 - 6.25, 16))
    guide = tube(R_DOOR, R_DOOR - GUIDE_B, GUIDE_H) - NB * RHO * SLOT_W * SLOT_H * GUIDE_B / 1e9
    return [("chamber shell", 1, tube(ri + T, ri, ls)), ("end ring", 2, ring),
            ("jacket half shell", 2, tube(DJ / 2 + TJ, DJ / 2, ls) / 2),
            ("door plate", 2, tube(R_DOOR, 0, TD)), ("guide ring", 2, guide),
            ("locking bar", 2 * int(NB), RHO * BAR_W * BAR_H * BAR_L / 1e9)]


def ring_blank():
    """Mass of the forged blank with 3 mm to machine on every face."""
    return tube(R_RING + 3, DI / 2 - 3, RING_T + LIP + COLLAR_L + 6)
