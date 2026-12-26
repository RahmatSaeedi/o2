"""Appendix E: register of seams, coverage of a coupon, limits of a pass, films, coupon length.

Lengths in mm, speeds in mm/min, power in W, arc energy in kJ/mm (no arc efficiency).
Coverage rule: NAVSEA S9074-AQ-GIB-010/248 (opened), a rule for naval ships. It is an example;
the governing code of the chamber (ASME IX or ISO 15614-1) was not opened.
Nothing here qualifies a procedure or a welder.
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "appD")]
from appD_data import guide_weld_lengths  # noqa: E402
from bookdata import read  # noqa: E402

pi = math.pi
INCH = 25.4
BOTH, BACKED, OPEN, FILLET = "both sides", "one side, strip", "one side, open", "fillet"
SPEED_LOW, SPEED, SPEED_HIGH = 75.0, 90.0, 95.0          # chapter 36, fill passes
ROOT_SPEED = 75.0
VOLTS, AMPS = 12.0, 150.0
ROOT_VOLTS, ROOT_AMPS = 11.0, 110.0
Q_MAX = 1.5                                              # kJ/mm, limit chosen in chapter 36
Q_WEAK = 60 * VOLTS * AMPS / 95.6 / 1000                 # both assumed errors of chapter 36 together; not its worst case
POWER = (1790.0, 1875.0)                                 # W, printed on WPS-01 for the fill passes
TORCH_GAS = 5 * 0.3048 ** 3 * 1000 / 60                  # L/min, 5 ft3/h: second limit of clause 4.7.7(f)
WIRE = 2.4
O2_MAX, T_MAX = 100.0, 150.0                             # ppm, C
FILM = 150.0


# ---- register --------------------------------------------------------------------------
@dataclass(frozen=True)
class Seam:
    numbers: tuple          # seam numbers of one row
    what: str
    kind: str
    t: float                # governing thickness for the coverage rule
    length: float | None    # each seam; None: not fixed by the drawings of chapter 35
    wps: str
    step: int | None        # step of the assembly in chapter 35


def register():
    w1, ring = read("ch35", "chamber_long_seam_length"), read("ch35", "chamber_ring_seam_length")
    jacket = read("ch35", "jacket_ring_seam_length")
    guide = guide_weld_lengths()                          # 12 pieces between the slots of the guide ring
    r = lambda a, b=None: tuple(range(a, (b or a) + 1))   # noqa: E731
    return [
        Seam(r(1), "chamber, long", BOTH, 8, w1, "WPS-01", 1),
        Seam(r(2, 3), "chamber to end ring", BOTH, 8, ring, "WPS-01", 3),
        Seam(r(4, 5), "jacket, long", BACKED, 4, w1, "WPS-02", 6),
        Seam(r(6, 7), "jacket to end ring", BACKED, 4, jacket, "WPS-02", 6),
        Seam((8, 10, 11, 12, 13), "nozzles N1, N3-N6 to chamber", OPEN, 8, pi * 40.6, "WPS-03", 4),
        Seam(r(9), "nozzle N2 to chamber", OPEN, 8, pi * 80, "WPS-03", 4),
        Seam(r(14, 23), "ten necks to jacket", FILLET, 4, None, "WPS-04", 6),
        Seam(r(24), "guide ring to door, inside", FILLET, 25, guide[0], "WPS-04", None),
        Seam(r(25), "guide ring to door, outside", FILLET, 25, guide[1], "WPS-04", None),
        Seam(r(26, 27), "wear plates to jacket", FILLET, 4, None, "WPS-04", 6),
    ]


# ---- coverage of a coupon --------------------------------------------------------------
# [start: covers]
def thickness_range(t):
    """Base metal thickness covered by a groove coupon of thickness t < 19 mm: Table VI, 'other'."""
    if not 1.5 <= t < 0.75 * INCH:
        raise ValueError("only this row of the table is used here")
    return min(t, INCH / 8), 2 * t


def covers(coupon_kind, coupon_t, seam_kind, seam_t, strict=True):
    """True when a groove coupon qualifies the seam, all other variables unchanged.
    The rule does not say what a two-sided coupon does for a one-sided seam. strict: nothing;
    otherwise clause 4.4.1.7 is read as covering the seams that keep their strip."""
    low, high = thickness_range(coupon_t)
    if seam_kind == FILLET:                              # note 10 of the table
        return seam_t >= 0.058 * INCH
    joints = {OPEN: (OPEN, BACKED, BOTH), BACKED: (BACKED, BOTH), BOTH: (BOTH,) if strict else (BOTH, BACKED)}
    return seam_kind in joints[coupon_kind] and low <= seam_t <= high
# [end: covers]


def covered(coupons, strict=True):
    """Seam numbers that at least one of the coupons (kind, thickness) covers."""
    return sorted(n for s in register() for n in s.numbers
                  if any(covers(k, t, s.kind, s.t, strict) for k, t in coupons))


def seams(numbers):
    """Seams behind the numbers: the machine has two doors, so W24 and W25 stand for two each."""
    return len(numbers) + sum(n in (24, 25) for n in numbers)


# ---- limits of a pass ------------------------------------------------------------------
def arc_energy(volts, amps, speed):
    return 60 * volts * amps / speed / 1000


def pass_time(length, speed):
    return length / speed


def power_window(speed):
    """Least and largest arc power (W) at a speed, for the fill passes on 8 mm."""
    return Q_WEAK * 1000 * speed / 60, Q_MAX * 1000 * speed / 60


def energy_if_model_too_good(ratio=1.6, low=(1.44, 24.0), nominal=(1.20, 20.4), need=14.5):
    """Arc energy needed when the heat model of chapter 36 melts `ratio` times too much:
    straight line between its results (kJ/mm, mm2) at 75 and 90 mm/min."""
    slope = (low[0] - nominal[0]) / (low[1] - nominal[1])
    return nominal[0] + slope * (need * ratio - nominal[1])


# [start: check_pass]
def check_pass(p, length):
    """Findings for one recorded pass; an empty list means: inside the draft limits."""
    out = []
    u = length / (p["seconds"] / 60)
    q = arc_energy(p["volts"], p["amps"], u)
    filler = pi * WIRE ** 2 / 4 * p["wire"] / length      # mm2 of weld metal added by the pass
    if p["kind"] == "fill":
        if not SPEED_LOW <= round(u, 1) <= SPEED_HIGH:
            out.append(f"speed {u:.1f} outside 75-95")
        power = p["volts"] * p["amps"]
        if not POWER[0] <= power <= POWER[1]:
            out.append(f"power {power:.0f} W outside 1790-1875")
        if q > Q_MAX:
            out.append(f"arc energy {q:.2f} over 1.5")
        if q < Q_WEAK:
            out.append(f"arc energy {q:.2f} under {Q_WEAK:.2f}")
    if p["kind"] != "fill" and filler > 7.5 * 1.01:       # root and back pass: at most 7.5 mm2
        out.append(f"filler {filler:.1f} over 7.5 mm2")
    if p["before"] > T_MAX:
        out.append(f"start at {p['before']:.0f} C, over 150")
    if p["kind"] == "root" and p["o2"] >= O2_MAX:
        out.append(f"oxygen {p['o2']:.0f} ppm, not under 100")
    return u, q, filler, out
# [end: check_pass]


# ---- films, coupon, qualification of the welder ----------------------------------------
def films_line(length, film=FILM, overlap=0.0):
    """Films for a straight seam: the first covers `film`, every next one film - overlap."""
    return 1 + max(0, math.ceil((length - film) / (film - overlap) - 1e-9))


def films_ring(length, film=FILM, overlap=0.0):
    """Films for a closed ring: every film overlaps the next one, also the last the first."""
    return math.ceil(length / (film - overlap) - 1e-9)


CUTS = [("discard", 25), ("tensile", 30), ("face bend", 30), ("root bend", 30), ("macro 90", 15),
        ("macro 95", 15), ("face bend", 30), ("root bend", 30), ("tensile", 30), ("discard", 25)]
SPARE = [("tensile", 30), ("face bend", 30), ("root bend", 30)]
KERF = 3.0


def coupon_length(pieces, kerf=KERF):
    return sum(w for _, w in pieces) + kerf * (len(pieces) - 1)


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    last = (date(y + m // 12, m % 12 + 1, 1) - date(y, m, 1)).days
    return date(y, m, min(d.day, last))


def lapsed(dates, months, on):
    """First day on which the period without use of the process had run out, or None."""
    for a, b in zip(dates, dates[1:] + [on]):
        if b > add_months(a, months):
            return add_months(a, months)
    return None


def quarter(d):
    return 4 * d.year + (d.month - 1) // 3


def quarter_missed(dates, on):
    """True when a finished calendar quarter between the first use and `on` has no use (clause 5.2.11)."""
    used = {quarter(d) for d in dates}
    return any(q not in used for q in range(min(used), quarter(on)))


def tensile_strength(force, width, t):
    return force / (width * t)
