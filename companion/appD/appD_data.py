"""Appendix D: what the sheets of the chamber CH-950 need beyond chapter 35, and checks between sheets.

Lengths in mm, angles in degrees, pressure and stress in MPa. Every size of chapters 34 and 35 is
imported (ch35_chamber, companion/design); only the choices of this appendix are typed here.
Teaching example: nothing here approves a pressure vessel.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "ch35"), os.path.dirname(HERE)]
import ch35_chamber as C  # noqa: E402
from bookdata import read  # noqa: E402

pi = math.pi
EDGE = 75.0                        # z of the shell edge behind each seal face (60 + 15)
Z_LOAD = C.L_IN - EDGE             # z of the shell edge on the loading side
SEAM_W1, SEAM_W4, SEAM_W5 = 120.0, 60.0, 240.0
R_TIP = 640.0                      # radius of the outer end of every neck, drawn in chapter 35
HUB_R = 150.0                      # radius of the place kept for the bar drive on the door sheet of chapter 35
BAR_TIP = 558.0                    # radius of the bar tip, bars locked

# tag: (service, DN, angle, z, wall it is welded to, bore, neck wall). Angle and z: nozzle schedule of
# chapter 35. Bore and wall of N7 to N10 are choices of this appendix (pipe sizes recalled).
NOZZLES = {
    "N1": ("steam to chamber", 25, 0, 475, "chamber", 26.6, 7.0),
    "N2": ("drain and vacuum", 50, 180, 1115, "chamber", C.NECK_ID, C.NECK_T),
    "N3": ("sterile air", 25, 0, 875, "chamber", 26.6, 7.0),
    "N4": ("safety valve, chamber", 25, 0, 1075, "chamber", 26.6, 7.0),
    "N5": ("chamber pressure", 25, 0, 275, "chamber", 26.6, 7.0),
    "N6": ("temperature, validation", 25, 270, 675, "chamber", 26.6, 7.0),
    "N7": ("steam to jacket", 20, 300, 275, "jacket", 20.5, 3.2),
    "N8": ("jacket condensate", 20, 180, 1235, "jacket", 20.5, 3.2),
    "N9": ("safety valve, jacket", 20, 30, 1075, "jacket", 20.5, 3.2),
    "N10": ("jacket pressure", 15, 330, 675, "jacket", 14.9, 3.2),
}
# sheets that must be checked when one sheet changes; symmetrical, because a size stands on both. Sheets 01 and 08 join every row.
RELATED = {
    "02": ("05-1", "06", "07"), "03": ("04-1", "04-2", "07"), "04-1": ("03", "04-2", "07"), "04-2": ("03", "04-1"),
    "05-1": ("02", "05-2", "06"), "05-2": ("05-1", "06", "07"), "06": ("02", "05-1", "05-2", "07"),
    "07": ("02", "03", "04-1", "05-2", "06"),
}


def related(sheet):
    return sorted({"01", "08", *RELATED[sheet]})


SADDLES = {"loading": 965.0, "sterile": 165.0}       # z of the middle of each saddle
SADDLE_W, SADDLE_HALF = 80.0, 53.0                    # axial width; half of the wrap angle


def outside(tag):
    return NOZZLES[tag][5] + 2 * NOZZLES[tag][6]


# ---- 1. marking a hole on a rolled cylinder -------------------------------------------------
def arc(theta, seam, diameter):
    """Distance along the girth of a circle of this diameter, from the seam to the angle theta."""
    return pi * diameter * ((theta - seam) % 360) / 360


SURFACE = {"flat": C.DI + C.T, "outer": C.DI + 2 * C.T}          # shell: mid-surface, tape on the outside
JACKET = {"flat": C.DJ + C.TJ, "outer": C.DJ + 2 * C.TJ}


def angle_if_marked(length, seam, diameter):
    return (seam + 360 * length / (pi * diameter)) % 360


def jacket_half(theta):
    """(half, seam at its left edge seen from outside)."""
    return ("lower", SEAM_W4) if SEAM_W4 < theta < SEAM_W5 else ("upper", SEAM_W5)


# ---- 2. can the jacket half pass the necks? -----------------------------------------------------
R_PASS = C.DJ / 2                  # inner face of the jacket: the neck must pass this face too
UPPER, TURNED, LOWER = 330.0, 315.0, 150.0            # directions of motion: middle of the upper half, turned, lower half


def beta(theta, direction=None):
    """Angle between a neck and the direction in which its jacket half moves in."""
    half = jacket_half(theta)[0]
    d = direction or (LOWER if half == "lower" else UPPER)
    return abs((theta - d + 180) % 360 - 180)


def slot_extra(r_tip, theta, half_width, radius=None, direction=None):
    """Extra girth length (mm) that the hole needs beyond the neck so that the half can pass; None: impossible.

    Holds for necks that stand out of the jacket (r_tip > radius).

    In the frame of the moving half every point of the neck runs on a straight line at a constant
    distance p = r sin(beta) + w cos(beta) from the centre line of the motion.
    """
    r = radius or R_PASS
    b = math.radians(beta(theta, direction))
    p = r_tip * math.sin(b) + half_width * math.cos(b)
    if p >= r:
        return None
    return r * (math.asin(p / r) - b - math.asin(half_width / r))


def edge_clearance(turn):
    """Gap between the edge of the half and the chamber when the direction is turned; overlap with the backing strips; largest turn."""
    r = C.DJ / 2
    return r * math.cos(math.radians(turn)) - (C.DI / 2 + C.T), r * (1 - math.cos(math.radians(turn))), \
        math.degrees(math.acos((C.DI / 2 + C.T) / r))


# ---- 3. bars ----------------------------------------------------------------------------------
def bar_travel(length=None, tip=BAR_TIP):
    """(design travel to the door rim, inner end locked, inner end unlocked, inner end where neighbours touch)."""
    length = length or C.BAR_L
    travel = tip - C.R_DOOR
    return travel, tip - length, tip - length - travel, C.BAR_W / 2 / math.tan(pi / C.NB)


def bar_travel_least():
    """Travel at which the tip leaves the collar of the end ring: the door is free, without clearance."""
    return BAR_TIP - (C.R_RING - C.COLLAR_B)


def bar_bearing():
    """Mean pressure of the bar on the window face, radius 530 to the tip."""
    return C.F_BAR / (C.BAR_W * (BAR_TIP - (C.R_RING - C.COLLAR_B)))


# ---- 4. opening reinforcement for every neck -----------------------------------------------------
def reinforcement(tag, wall=None, neck=None):
    """(needed, spare in the wall, spare in the neck) mm2, corroded, thinnest accepted walls.

    The chamber wall and its needed thickness (yielding counted) come from companion/revised_vessel. N1 to N6 also
    cross the jacket: call with wall="jacket" for that hole (round hole only).
    """
    wall, bore, neck = wall or NOZZLES[tag][4], NOZZLES[tag][5], neck or NOZZLES[tag][6]
    if wall == "chamber":
        t = read("revised_vessel", "chamber_wall_thinnest_corroded")
        tr = read("revised_vessel", "chamber_wall_required_revised") - C.CA
    else:
        t = C.TJ - C.MINUS - C.CA
        tr = C.P * (C.DJ / 2 + C.CA) / (C.S - 0.6 * C.P)
    return C.opening(bore + 2 * C.CA, t, tr, neck - C.CA, 1.0)


# ---- 4b. welds of the guide ring --------------------------------------------------------------
def guide_weld_lengths():
    """(W24, W25) of one door: full circle minus the 12 slots, which are open at the face of the door."""
    return tuple(2 * pi * r - C.NB * C.SLOT_W for r in (C.R_DOOR - C.GUIDE_B, C.R_DOOR))


def bridge_with_ring(outer_radius):
    """Stress in the bridge (MPa) by the relations of chapter 35 when the ring ends at this radius (inner radius 465)."""
    t, a = C.TD - C.CA, C.DG / 2
    b, inner = outer_radius - (C.R_DOOR - C.GUIDE_B), C.R_DOOR - C.GUIDE_B
    ring_i, r = C.guide_ring_i(t) * b / C.GUIDE_B / 2, (outer_radius + inner) / 2
    slope = C.door(t, C.R_BAR - a, ring_i, r)["slope"]
    return C.EM * (t / 2 + C.GUIDE_H) * slope / r


# ---- 5. distances between things on one cylinder ----------------------------------------------------
def spacings():
    """[(what, gap in mm)] : smallest gaps along the jacket surface, edge to edge."""
    r = C.DJ / 2 + C.TJ
    out, tags = [], list(NOZZLES)
    for i, a in enumerate(tags):
        for b in tags[i + 1:]:
            d_ang = abs((NOZZLES[a][2] - NOZZLES[b][2] + 180) % 360 - 180)
            dist = math.hypot(math.radians(d_ang) * r, NOZZLES[a][3] - NOZZLES[b][3])
            out.append((f"{a} - {b}", dist - (outside(a) + outside(b)) / 2))
        for seam, ang in (("W4", SEAM_W4), ("W5", SEAM_W5)):
            d_ang = abs((NOZZLES[a][2] - ang + 180) % 360 - 180)
            out.append((f"{a} - {seam}", math.radians(d_ang) * r - outside(a) / 2))
        out.append((f"{a} - W6/W7", min(NOZZLES[a][3] - EDGE, Z_LOAD - NOZZLES[a][3]) - outside(a) / 2))
        if NOZZLES[a][4] == "chamber":
            d_ang = abs((NOZZLES[a][2] - SEAM_W1 + 180) % 360 - 180)
            out.append((f"{a} - W1", math.radians(d_ang) * (C.DI / 2 + C.T) - outside(a) / 2))
    for side, z in SADDLES.items():
        out.append((f"saddle {side} - W6/W7", min(z - EDGE, Z_LOAD - z) - SADDLE_W / 2))
        out.append((f"saddle {side} - W4/W5", math.radians(abs(SEAM_W5 - 180) - SADDLE_HALF) * r))
        out += [(f"saddle {side} - {a}", abs(NOZZLES[a][3] - z) - SADDLE_W / 2 - outside(a) / 2)
                for a in tags if NOZZLES[a][2] == 180]
    return sorted(out, key=lambda x: x[1])


# ---- 6. jacket that cools with its valves shut -------------------------------------------------------
def jacket_collapse():
    """Collapse pressure of the corroded jacket (formula of chapter 34, length between the end rings)."""
    t = C.TJ - C.MINUS - C.CA
    do = C.DJ + 2 * C.CA + 2 * t
    k = t / do
    return 2.42 * C.EM * k ** 2.5 / ((1 - C.NU ** 2) ** 0.75 * ((C.L_IN - 2 * EDGE) / do - 0.45 * math.sqrt(k)))


# ---- 7. gasket circle -----------------------------------------------------------------------------------
GROOVE_W, GROOVE_D, SEAL_H = 12.5, 16.0, 13.0


def door_force(diameter):
    return C.P * pi * diameter ** 2 / 4


# ---- 8. masses ------------------------------------------------------------------------------------------
def neck_mass(tag):
    inner = C.DI / 2 if NOZZLES[tag][4] == "chamber" else C.DJ / 2
    return C.tube(outside(tag) / 2, NOZZLES[tag][5] / 2, R_TIP - inner)


# ---- 9. a change that runs through the sheets --------------------------------------------------------------
def thicker_door(td):
    """Sizes that follow the door thickness: L1, window start, collar length, overall length, door mass."""
    more = td - C.TD
    return {"L1": C.L1 + more, "window from": 28 + more, "collar": C.COLLAR_L + more,
            "end ring": dict((k, m) for k, _, m in C.bill())["end ring"] + C.tube(C.R_RING, C.R_RING - C.COLLAR_B, more),
            "overall": C.L_IN + 2 * (C.COLLAR_L + more), "door mass": C.tube(C.R_DOOR, 0, td),
            "left to machine from plate 35": 35 - C.MINUS - td,
            "total mass change": 2 * (C.tube(C.R_DOOR, 0, more) + C.tube(C.R_RING, C.R_RING - C.COLLAR_B, more))}
