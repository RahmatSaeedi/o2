"""Chapter 36: heat, metallurgy, flaws and tests of the chamber welds (relations only).

SI units inside the heat functions; lengths of flaws and plates in mm, stresses in MPa.
Dimensions of the chamber: companion/design (chapter 34); weld lengths and groove: chapter 35.
Teaching example: nothing here qualifies a weld procedure or approves a pressure vessel.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant  # noqa: E402

pi = math.pi
K = constant("mean_thermal_conductivity_316l_to_melting")        # W/(m K)
C = constant("mean_heat_capacity_316l_to_melting")               # J/(kg K)
RHO = constant("density_316l_300k")                              # kg/m3
H_MELT = constant("enthalpy_of_molten_316l")                     # J/kg above 25 C
T_MELT = constant("melting_temperature_316l") - 273.15           # C
ETA = constant("arc_efficiency_gtaw")
EY = constant("youngs_modulus_austenitic_steel") * 1000          # MPa
ALPHA_HOT = constant("thermal_expansion_austenitic_steel_to_500c")
RC = RHO * C                                                     # J/(m3 K)
A_TH = K / RC                                                    # m2/s
E_VOL = RHO * H_MELT / 1e9                                       # J/mm3 to melt from 25 C


# ---- heat ------------------------------------------------------------------------------
def heat_input(volts, amps, speed, eta=1.0):
    """J per metre of weld; speed in m/s."""
    return eta * volts * amps / speed


# [start: field]
def field(q, u, xi, y, z, t, t0=20.0, images=12):
    """Temperature (C) near a point source q (W) that moves with u (m/s) on a plate of thickness t.
    xi: distance ahead of the source; both faces of the plate are insulated (mirror sources)."""
    total = 0.0
    for n in range(-images, images + 1):
        r = math.sqrt(xi * xi + y * y + (z - 2 * n * t) ** 2)
        total += math.exp(-u * (xi + r) / (2 * A_TH)) / r
    return t0 + q / (2 * pi * K) * total
# [end: field]


def peak(q, u, y, z, t, t0=20.0, images=6):
    """Highest temperature at a point (y, z) while the source passes."""
    r = math.hypot(y, z)
    f = lambda s: -field(q, u, s, y, z, t, t0, images)                  # noqa: E731
    lo, hi = -(u * r * r / A_TH + 6 * r), r
    grid = [lo + (hi - lo) * k / 30 for k in range(31)]
    i = min(range(31), key=lambda k: f(grid[k]))
    a, b = grid[max(i - 1, 0)], grid[min(i + 1, 30)]
    g = (math.sqrt(5) - 1) / 2
    for _ in range(18):
        c, d = b - g * (b - a), a + g * (b - a)
        a, b = (a, d) if f(c) < f(d) else (c, b)
    return -f((a + b) / 2)


def melted_area(q, u, t, t0=20.0, n=24, images=6):
    """Area (mm2) of the cross section whose peak enthalpy reaches the molten state.
    The heat of fusion counts as a higher melting temperature: H_MELT / C."""
    need = t0 + H_MELT / C - (t0 - 25.0)
    area = 0.0
    for j in range(n):                                            # strips through the thickness
        z = (j + 0.5) * t / n
        if peak(q, u, 1e-6, z, t, t0, images) < need:
            continue
        lo, hi = 1e-6, 0.03
        for _ in range(16):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if peak(q, u, m, z, t, t0, images) > need else (lo, m)
        area += 2 * lo * t / n
    return area * 1e6


def cooling_thin(q_line, t, hot, cold, t0):
    """Seconds between two temperatures on the axis, heat spreads sideways only."""
    return (q_line / t) ** 2 / (4 * pi * K * RC) * (1 / (cold - t0) ** 2 - 1 / (hot - t0) ** 2)


def cooling_thick(q_line, hot, cold, t0):
    return q_line / (2 * pi * K) * (1 / (cold - t0) - 1 / (hot - t0))


def limit_thickness(q_line, hot, cold, t0):
    """Thickness (m) at which the two formulas agree."""
    return math.sqrt(q_line / (2 * RC) * (1 / (cold - t0) + 1 / (hot - t0)))


def cooling_field_surface(q, u, t, hot, cold, t0):
    """As cooling_field, on the face that carries the arc."""
    return cooling_field(q, u, t, hot, cold, t0, 0.0)


def cooling_field(q, u, t, hot, cold, t0, z=None):
    """Second route: read both times on the axis of the full field, mid-thickness."""
    z = t / 2 if z is None else z

    def when(temp):
        lo, hi = 0.05, 5000.0                                     # seconds behind the source
        for _ in range(60):
            m = math.sqrt(lo * hi)
            lo, hi = (m, hi) if field(q, u, -u * m, 0.0, z, t, t0, 40) > temp else (lo, m)
        return lo
    return when(cold) - when(hot)


def wait_thin(q_line, t, temp, t0):
    """Seconds until the seam of a wide plate has cooled to `temp`."""
    return (q_line / (t * (temp - t0))) ** 2 / (4 * pi * K * RC)


def start_of_seam(q_line, t, period, passes, alpha=0.0, t0=20.0):
    """Temperature (C) at the start of the seam just before pass number `passes` + 1.
    Every earlier pass adds its own thin-plate rise; both faces lose heat with coefficient alpha (W/m2 K)."""
    s = (q_line / t) ** 2 / (4 * pi * K * RC)
    return t0 + sum(math.sqrt(s / (n * period)) * math.exp(-2 * alpha * n * period / (RC * t)) for n in range(1, passes + 1))


# ---- groove and wire -------------------------------------------------------------------
def v_area(t, gap, angle):
    return gap * t + t * t * math.tan(math.radians(angle / 2))


def double_v_area(t, gap, angle):
    return gap * t + t * t / 2 * math.tan(math.radians(angle / 2))


# ---- weld metal ------------------------------------------------------------------------
def equivalents(cr, ni, mo, c, n, nb=0.0, cu=0.0):
    """Chromium and nickel equivalents of the WRC-1992 diagram; mass per cent."""
    return cr + mo + 0.7 * nb, ni + 35 * c + 20 * n + 0.25 * cu


# Lines read by eye from the printed WRC-1992 diagram: Cr_eq at Ni_eq 11 and at Ni_eq 15
WRC = {0: (16.0, 19.30), 2: (17.16, 20.44), 4: (17.93, 21.31), 6: (18.34, 21.87), 8: (18.87, 22.46),
       10: (19.32, 23.00), 12: (19.75, 23.50)}
MODE = [(17.0, 11.73), (18.0, 12.50), (20.0, 14.22), (21.0, 14.92), (22.0, 15.72), (23.0, 16.48), (23.6, 17.0)]


def ferrite(cr_eq, ni_eq):
    """Ferrite number from the read lines (about +-1), Ni_eq 10 to 17, FN 0 to 12."""
    pts = [(fn, a + (b - a) * (ni_eq - 11) / 4) for fn, (a, b) in WRC.items()]
    for (f1, x1), (f2, x2) in zip(pts, pts[1:]):
        if x1 <= cr_eq <= x2:
            return f1 + (f2 - f1) * (cr_eq - x1) / (x2 - x1)
    raise ValueError("outside the lines that were read")


def ferrite_first(cr_eq, ni_eq):
    """True where the metal solidifies with ferrite first (below the AF/FA line)."""
    for (x1, y1), (x2, y2) in zip(MODE, MODE[1:]):
        if x1 <= cr_eq <= x2:
            return ni_eq < y1 + (y2 - y1) * (cr_eq - x1) / (x2 - x1)
    raise ValueError("outside the line that was read")


def mix(filler, plate, w):
    """Composition of the weld; w = mass fraction that comes from the melted plate."""
    return tuple((1 - w) * f + w * p for f, p in zip(filler, plate))


# ---- gas -------------------------------------------------------------------------------
def purge_volumes(c0, c, c_end=0.0):
    """Number of volume changes until the oxygen fraction falls from c0 to c."""
    return math.log((c0 - c_end) / (c - c_end))


# ---- forming, shrinkage ----------------------------------------------------------------
def roll_radius(radius, t, proof, nu=0.3):
    """Mean radius to roll, so that the elastic return ends at `radius` (elastic-ideally plastic)."""
    return 1 / (1 / radius + 3 * proof * (1 - nu * nu) / (EY * t))


def shrinkage(q_line, t):
    """Shortening (mm) across a held seam for one pass; q_line J/m, t in mm. An estimate, not a bound."""
    return ALPHA_HOT * q_line / (RC * t / 1000) * 1000


# ---- flaws -----------------------------------------------------------------------------
def root_factor(t, a):
    """Stress at an unwelded root of depth a / nominal stress: pull and bending in the rest."""
    rest = t - a
    return t / rest * (1 + 3 * a / rest)


def swings_to_failure(rng, cl="W"):
    a, m, c, r = {"D": (1.52e12, 3, 4.33e15, 5), "W": (1.60e11, 3, 1.02e14, 5)}[cl]
    n = a / rng ** m
    return n if n <= 1e7 else c / rng ** r


# ---- examination -----------------------------------------------------------------------
def slab_path(w, height, tilt):
    """Longest path (mm) of a ray in a thin flat gap of width w; tilt from the beam in degrees."""
    f = math.radians(tilt)
    return height / math.cos(f) if height * math.sin(f) <= w * math.cos(f) else w / math.sin(f)


def contrast(mu, path):
    return 1 - math.exp(-mu * path)


def found(p, n):
    """Chance that n pieces, taken at random, contain at least one bad piece; share p is bad."""
    return 1 - (1 - p) ** n


def bend_strain(t, former):
    """Strain of the outer fibre of a plate bent around a former of diameter `former`."""
    return t / (former + t)


# ---- water test ------------------------------------------------------------------------
def shell_growth(p, r, t, nu=0.3):
    """Relative growth of the volume of a closed thin cylinder: twice the hoop strain + the axial strain."""
    return p * r / (EY * t) * (2.5 - 2 * nu)


def door_volume(p, a, t, nu=0.3):
    """Volume (mm3) behind a simply supported round plate of radius a that bows under pressure p."""
    d = EY * t ** 3 / 12 / (1 - nu * nu)
    k = (5 + nu) / (1 + nu)
    return pi * p * a ** 6 / (64 * d) * (k / 2 - 1 / 6)


def door_bow(p, a, t, nu=0.3):
    d = EY * t ** 3 / 12 / (1 - nu * nu)
    return (5 + nu) / (1 + nu) * p * a ** 4 / (64 * d)
