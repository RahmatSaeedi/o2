"""Chapter 37, relations of the RO skid: turning in a corridor, centre of gravity, slings, tipping,
closed water balance, signal check, and the completeness check of a test pack.

Lengths in m, masses in kg, forces in N unless a name says otherwise.
"""
from __future__ import annotations

import math

G = 9.80665
# name: mass kg, x from the left end, z above the floor (m); teaching assumptions, housings from the maker's sheet
PARTS = {
    "frame": (150.0, 1.70, 0.80),
    "pump and motor": (35.0, 0.45, 0.35),
    "cartridge filter": (20.0, 0.95, 0.70),
    "three housings, empty": (30.0, 1.70, 1.25),
    "steel pipe and valves": (45.0, 1.50, 0.95),
    "plastic pipe": (10.0, 2.00, 0.90),
    "control panel": (40.0, 0.30, 1.35),
    "instruments and cable trays": (10.0, 0.90, 1.20),
}
SKID = (3.40, 0.90, 1.80)          # length, width, height


def corridor_width(length, width):
    """Smallest equal corridor in which a rectangle turns a right-angled corner: (L/2 + b)/sqrt 2."""
    return (length / 2 + width) / math.sqrt(2)


def corridor_width_search(length, width, steps=20000):
    """Second route: largest width needed over all angles, without calculus."""
    need = 0.0
    for i in range(1, steps):
        a = math.pi / 2 * i / steps
        need = max(need, (length * math.sin(a) * math.cos(a) + width) / (math.sin(a) + math.cos(a)))
    return need


def centre(parts):
    m = sum(p[0] for p in parts.values())
    return m, sum(p[0] * p[1] for p in parts.values()) / m, sum(p[0] * p[2] for p in parts.values()) / m


def lug_loads(mass, xg, x1, x2):
    """Vertical load on the two pairs of lifting lugs at x1 and x2."""
    w = mass * G
    return w * (x2 - xg) / (x2 - x1), w * (xg - x1) / (x2 - x1)


def sling(load, legs, angle):
    """Tension in one leg; angle in degrees from the horizontal."""
    return load / (legs * math.sin(math.radians(angle)))


def leg_angle(height, along, across):
    """Angle (degrees, from the horizontal) of a sling leg from a lug to a hook `height` above the lugs."""
    return math.degrees(math.atan2(height, math.hypot(along, across)))


def tip_angle(width, zg):
    return math.degrees(math.atan(width / 2 / zg))


def closure(feed, permeate, concentrate, rel):
    """Residual of the water balance and its standard uncertainty; rel = relative standard uncertainty."""
    return feed - permeate - concentrate, rel * math.sqrt(feed ** 2 + permeate ** 2 + concentrate ** 2)


def signal(x, low, high):
    return 4 + 16 * (x - low) / (high - low)


# [start: gaps]
def gaps(joints, need=("heat 1", "heat 2", "welder", "purge", "visual")):
    """Joints with an incomplete record; steam waits until there are none."""
    return {j: [k for k in need if not rec.get(k)] for j, rec in joints.items()
            if any(not rec.get(k) for k in need)}
# [end: gaps]


def example_pack():
    """Fifteen joints of the steam main with two gaps put in on purpose."""
    joints = {f"J{i:02d}": {"heat 1": "A17", "heat 2": "A17" if i not in (1, 3, 4, 6, 7, 8, 9) else "B02",
                            "welder": "W2" if i % 2 else "W5", "purge": 45, "visual": "ok"} for i in range(1, 16)}
    joints["J07"]["heat 2"] = None
    joints["J11"]["purge"] = None
    return joints
