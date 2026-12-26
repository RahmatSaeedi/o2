"""Revised values for the pressure vessel, its doors, welds, supports and transport.

    python companion/revised_vessel/revised_vessel.py

The first design in companion/design stays as it is. This program recalculates the points on which
the chapters disagreed and publishes one answer for each under the name "revised_vessel".
Lengths in mm, forces in N, pressure and stress in MPa unless a name says otherwise.
Worked example: nothing here releases a pressure vessel for manufacture.
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bookdata  # noqa: E402
from bookdata import constant, publish, read  # noqa: E402

DAY = "2026-12-25"
PROGRAM = "companion/revised_vessel/revised_vessel.py"
G, NU = 9.80665, 0.3


def d(key):
    return read("design", key)


DI, LEN, T_NOM, CA = (d("chamber_" + k) for k in ("inside_diameter", "inside_length", "wall_nominal", "corrosion_allowance"))
P_D, P_EXT, P_T = d("chamber_design_pressure"), d("chamber_design_external_pressure"), d("chamber_test_pressure")
S, EY, SF = d("chamber_allowable_stress"), d("chamber_elastic_modulus"), d("chamber_buckling_safety_factor")
DJ, TJ, DG = d("jacket_inside_diameter"), d("jacket_wall_nominal"), d("door_gasket_diameter")
P_ATM = d("atmospheric_pressure") / 1000
ALPHA = constant("thermal_expansion_austenitic_steel")

# ---- inputs that companion/design does not hold; each is named in the README ----------------------
YIELD_150, YIELD_RECALLED = 150.0, 131.0        # yield stress of 316L at 150 C: tube table opened by ch 34; recalled
MINUS, POLISH, U_GAUGE = 0.3, 0.2, 0.05         # plate minus tolerance, planned polish, better thickness gauge (U95)
GROOVE = 12.5                                   # width of the gasket groove on sheet 3
BAR_ARM, BAR_DRAWN, BAR_NEW = 20.0, (40.0, 30.0), (50.0, 30.0)
RIM_SPRING = 4.813e5                            # N/mm, chapter 35: force that a step of 1 mm moves to one bar
E_COLD = 200000.0                               # MPa, steel on the day of the water test (chapter 36)
FRAME_PARTS = 410.0                             # kg, frame, pump, valves, insulation, panel (assumed, chapter 39)
JACKET_WATER, CHAMBER_WATER = 171.0, 957.0      # kg
PIPE_OD, PIPE_WALL, PIPE_W, PIPE_SLOPE = 26.67, 2.11, 28.15e-3, 0.01      # DN20 main; N/mm insulated and full
PIPE25 = (33.40, 2.77, 39.5e-3)                  # DN25 main: outside, wall, N/mm insulated (40 mm) and full of water
SKID = (3400.0, 900.0)
SET_PRESSURE = read("revised_steam", "operating_set_pressure")          # kPa absolute at 135.5 C
RAMP, POOR_FILM = 10.0, 200.0                    # K/min for the jacket (assumed); W/(m2 K) on a wet chamber wall
SENSOR = 0.05                                    # kPa, U95 of the door switch PDS-107 (chapter 22)
RING_HEAT = 113.0                                # kJ/K of guide rings and bars that cool with the open doors (chapter 35)


# ---- 1. pressure swings --------------------------------------------------------------------------
def swings(evacuations=None):
    """(cycles, small swings a cycle, all swings). Every evacuation but the first follows a pulse that falls back to
    10 kPa: a small swing. The last evacuation is followed by the heating: the large swing. With three evacuations the
    third pulse runs on into the heating and belongs to the large swing."""
    n, e = d("chamber_life_cycles"), evacuations or d("vacuum_pulses")
    return n, e - 1, n * e


# ---- 2. wall under outside pressure --------------------------------------------------------------
def collapse(t, length=LEN):
    """Elastic collapse pressure (Windenburg and Trilling) of the shell whose corroded wall is t."""
    do = DI + 2 * CA + 2 * t
    x = t / do
    return 2.42 * EY * x ** 2.5 / ((1 - NU ** 2) ** 0.75 * (length / do - 0.45 * math.sqrt(x)))


def collapse_yield(t, sy):
    """Collapse with yielding: sy (1 - sy / (4 s_el)), the parabola used in chapter 34."""
    do = DI + 2 * CA + 2 * t
    s_el = collapse(t) * do / (2 * t)
    return 2 * t / do * sy * (1 - sy / (4 * s_el))


def bisect(f, a, b):
    fa = f(a)
    for _ in range(90):
        m = (a + b) / 2
        if fa * f(m) <= 0:
            b = m
        else:
            a, fa = m, f(m)
    return (a + b) / 2


def wall(sy=None):
    """Corroded wall that carries SF times the outside pressure."""
    f = collapse if sy is None else (lambda t: collapse_yield(t, sy))
    return bisect(lambda t: f(t) / SF - P_EXT, 4, 20)


def round_up(x, step=0.1):
    return math.ceil(x / step - 1e-9) * step


def roundness(t, w0=None):
    """Greatest radial deviation for stress S in the wall t, or the stress at the deviation w0."""
    r = DI / 2 + CA + t / 2
    n, grow = P_EXT * r, 1 / (1 - P_EXT / (collapse(7.0) * (t / 7.0) ** 2.5))
    if w0 is None:
        return (S - n / t) * t ** 2 / (6 * n * grow)
    return n / t + 6 * n * w0 * grow / t ** 2


def neck(bore, t, tr):
    """Neck wall, corrosion allowance included, that replaces the metal of a hole of corroded bore."""
    rest = bore * tr - bore * (t - tr)
    tn = rest / (5 * t)
    return CA + (tn if tn >= t else math.sqrt(rest / 5))


# ---- 3. door: gasket circle and bars -------------------------------------------------------------
def door_force(diameter, p=P_D):
    return p * math.pi * diameter ** 2 / 4


def bar_stress(force, section):
    b, h = section
    return force * BAR_ARM / (b * h ** 2 / 6)


def neighbour_share(n=12):
    """Force on the bar next to a missing one / equal share: closed beam under even load on n supports, one removed.

    Force method: the removed support gives back one reaction; influence from the periodic beam solved by Fourier sums.
    """
    k = [j for j in range(-600, 601) if j != 0]
    bend = [sum(math.cos(2 * math.pi * j * m / n) / j ** 4 for j in k) for m in range(n)]
    size = n - 1                                       # supports 1 .. n-1; unknown reactions + level of the rim
    rows = [[bend[abs(a - b) % n] for b in range(1, n)] + [1.0, 0.0] for a in range(1, n)]
    rows.append([1.0] * size + [0.0, float(n)])
    m = len(rows)
    for c in range(m):
        p = max(range(c, m), key=lambda i: abs(rows[i][c]))
        rows[c], rows[p] = rows[p], rows[c]
        for i in range(m):
            if i != c:
                q = rows[i][c] / rows[c][c]
                rows[i] = [x - q * y for x, y in zip(rows[i], rows[c])]
    return rows[0][-1] / rows[0][0]


def even_step(section, force):
    """Height step of one bar that brings it to S when the step moves RIM_SPRING N/mm."""
    b, h = section
    return (S * b * h ** 2 / 6 / BAR_ARM - force) / RIM_SPRING


# ---- 4. weld root of chapter 36 with two small swings -------------------------------------------
def life(ds):
    """Class W in a hot, wet place read as chapter 36 does: two branches that meet at ten million swings."""
    n = 1.60e11 / ds ** 3
    return n if n <= 1e7 else 1.02e14 / ds ** 5


def root_life_years(gap, small_swings=2, top=None):
    """Years until failure of a butt weld whose root is open by gap mm in the 7 mm wall."""
    t = T_NOM - CA
    r = DI / 2 + CA + t / 2
    rest = t - gap
    factor = t / rest * (1 + 3 * gap / rest)
    big = ((top or d("exposure_pressure")) - d("pulse_low_pressure")) / 1000
    small = (d("pulse_high_pressure") - d("pulse_low_pressure")) / 1000
    damage = 1 / life(factor * big * r / t) + small_swings / life(factor * small * r / t)
    return 1 / damage / (d("chamber_life_cycles") / 20)


def door_damage(detail, small_swings, top, diameter=DG):
    """Used share of the life x 3 at the centre of the corroded door (Miner's sum, curves of chapter 34)."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ch34"))
    import ch34_door as door
    import ch34_life as lf
    n, k = d("chamber_life_cycles"), (diameter / DG) ** 2
    low = d("pulse_low_pressure") / 1000
    big, small = top / 1000 - low, d("pulse_high_pressure") / 1000 - low
    return 3 * lf.damage([(k * door.door_state(p, 29)[0], m) for p, m in ((big, n), (small, small_swings * n))], detail, 29)


# ---- 5. water test -------------------------------------------------------------------------------
def door_energy(t, e, p):
    """Strain energy (J) of one simply supported round plate under pressure p."""
    a, stiff = DG / 2, e * t ** 3 / (12 * (1 - NU ** 2))
    volume = math.pi * p * a ** 6 / (64 * stiff) * ((5 + NU) / (1 + NU) / 2 - 1 / 6)      # mm3
    return p * volume / 2 / 1000


def air_energy(p_gauge, p_atm):
    """(all work of the air, part left after pushing the atmosphere away) in kJ, expansion without heat."""
    v, p1 = d("chamber_volume"), p_gauge + p_atm
    v2 = v * (p1 / p_atm) ** (1 / 1.4)
    total = (p1 * v - p_atm * v2) / 0.4
    return total * 1000, (total - p_atm * (v2 - v)) * 1000


# ---- 6. jacket against chamber -------------------------------------------------------------------
def largest_lag(jacket=TJ, chamber=T_NOM, film_j=None, film_c=None, cells=12):
    """Largest (mean jacket - mean chamber) temperature / sudden step; both walls touch steam of one temperature and are
    insulated on the other face. film: W/(m2 K), None = perfect. Implicit steps, tested against the series solution."""
    k, rho_c, walls = 16.0, 8000.0 * 500.0, []
    dt = 0.02 * (chamber / 4) ** 2 / 4
    for t, film in ((jacket, film_j), (chamber, film_c)):
        h = t / 1000 / cells
        walls.append([[0.0] * cells, 1 / ((1 / film if film else 0.0) + h / 2 / k), k / h, rho_c * h / dt])
    best = 0.0
    for _ in range(20000):
        for w in walls:
            u, g0, g, c = w                                      # tridiagonal solution of one implicit step
            a, b = [0.0] * cells, [0.0] * cells
            for i in range(cells):
                left = g0 if i == 0 else g
                right = 0.0 if i == cells - 1 else g
                diag, rhs = c + left + right, c * u[i] + (g0 if i == 0 else 0.0)
                if i:
                    diag, rhs = diag - g * a[i - 1], rhs + g * b[i - 1]
                a[i], b[i] = right / diag, rhs / diag
            for i in reversed(range(cells)):
                u[i] = b[i] + (a[i] * u[i + 1] if i < cells - 1 else 0.0)
        gap = (sum(walls[0][0]) - sum(walls[1][0])) / cells
        if gap < 0.9 * best:
            break
        best = max(best, gap)
    return best


def ramp_difference(rate=RAMP, film_j=5000.0, film_c=POOR_FILM):
    """Steady difference (K) while both walls warm at `rate` K/min: heat for each wall through its own film."""
    return 8000 * 500 * rate / 60 * (T_NOM / 1000 / film_c - TJ / 1000 / film_j)


LAGS = (("corroded 3 / 7, perfect films", 3, 7, None, None), ("new 4 / 8, perfect films", 4, 8, None, None),
        ("corroded 3 / 7, 5000 / 5000", 3, 7, 5000, 5000), ("new 4 / 8, 5000 / 1000", 4, 8, 5000, 1000))


def stress_limit_temperature():
    """Difference (K) at which the butt weld jacket - end ring reaches 0.85 S; jacket colder, corroded walls."""
    tc, tj = T_NOM - CA, TJ - CA
    ac, aj = math.pi * (DI + 2 * CA + tc) * tc, math.pi * (DJ + 2 * CA + tj) * tj
    steam = P_D * ((DJ / 2) ** 2 - (DI / 2 + T_NOM) ** 2) / (DJ + TJ)
    return (0.85 * S - steam / tj) / (EY * ALPHA) * (ac + aj) / ac


def jacket_collapse():
    """Elastic collapse of the thinnest corroded jacket (4 - 0.3 - 1 mm) between the end rings, no steam inside."""
    t, length = TJ - MINUS - CA, read("ch35", "chamber_shell_length")
    do = DJ + 2 * CA + 2 * t
    x = t / do
    return 2.42 * EY * x ** 2.5 / ((1 - NU ** 2) ** 0.75 * (length / do - 0.45 * math.sqrt(x)))


def cold_start_steam(mass):
    """kg of steam that heats this mass of steel from 22 to 134 C (0.50 kJ/(kg K), 2110.6 kJ/kg, chapter 19)."""
    return mass * 0.50 * 112 / 2110.6


# ---- 7. pipe supports ----------------------------------------------------------------------------
def pipe_ei(e=200000.0, od=PIPE_OD, wall=PIPE_WALL):
    return e * math.pi / 64 * (od ** 4 - (od - 2 * wall) ** 4)


def weight_stress(span, od, wall, w, continuous=True):
    """MPa from the own weight: continuous pipe 0.107 w L2, simple span w L2 / 8."""
    return (0.107 if continuous else 0.125) * w * span ** 2 * od / 2 / pipe_ei(1.0, od, wall)


def support_tolerance(span, spans=6, cells=10, pipe=(PIPE_OD, PIPE_WALL, PIPE_W)):
    """(one simple span, continuous pipe): height error in mm of every support, both ways, that leaves no rising part.

    Stiffness method with beam elements; the slopes are linear in the support errors."""
    ei, w = pipe_ei(od=pipe[0], wall=pipe[1]), pipe[2]
    single = (PIPE_SLOPE * span - w * span ** 4 / (24 * ei)) / 2
    h, nodes = span / cells, spans * cells + 1
    size = 2 * nodes
    ke = [[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h], [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]]
    fe = [w * h / 2, w * h * h / 12, w * h / 2, -w * h * h / 12]
    k, f = [[0.0] * 4 for _ in range(size)], [0.0] * size                  # symmetric band, half width 4
    for e in range(nodes - 1):
        for a in range(4):
            f[2 * e + a] += fe[a]
            for b in range(a, 4):
                k[2 * e + a][b - a] += ke[a][b] * ei / h ** 3
    big = 1e14
    held = [2 * cells * i for i in range(spans + 1)]
    for i in held:
        k[i][0] += big
    for i in range(size):                                                   # band elimination
        for j in range(1, 4):
            if i + j < size and k[i][j]:
                q = k[i][j] / k[i][0]
                for c in range(j, 4):
                    k[i + j][c - j] -= q * k[i][c]
                k[i][j] = q

    def solve(rhs):
        x = rhs[:]
        for i in range(size):
            for j in range(1, 4):
                if i + j < size:
                    x[i + j] -= k[i][j] * x[i]
        for i in reversed(range(size)):
            x[i] = x[i] / k[i][0] - sum(k[i][j] * x[i + j] for j in range(1, 4) if i + j < size)
        return x
    own = solve(f)[1::2]
    unit = [solve([big if i == s else 0.0 for i in range(size)])[1::2] for s in held]
    return single, min((PIPE_SLOPE - own[i]) / sum(abs(u[i]) for u in unit) for i in range(nodes))


# ---- 8. corridor ---------------------------------------------------------------------------------
def corridor(length, width, margin=100.0):
    return (length / 2 + width) / math.sqrt(2) + 2 * margin


def longest(width, passage, margin=100.0):
    return 2 * ((passage - 2 * margin) * math.sqrt(2) - width)


def values():
    n, small, total = swings()
    te, ty, tr = wall(), wall(YIELD_150), wall(YIELD_RECALLED)
    limit = round_up(ty + CA)
    thin = limit - CA
    f1, f2 = door_force(DG), door_force(DG + GROOVE)
    share = neighbour_share()
    vessel = read("ch35", "sterilizer_vessel_mass")
    v = dict(cycles=n, small=small, swings=total, te=te, ty=ty, tr=tr, limit=limit, thin=thin,
             after=limit + U_GAUGE, before=limit + POLISH + U_GAUGE, plate=T_NOM - MINUS,
             grind=T_NOM - MINUS - limit - U_GAUGE,
             allow7=collapse_yield(T_NOM - CA, YIELD_150) / SF, allow7r=collapse_yield(T_NOM - CA, YIELD_RECALLED) / SF,
             allow8=collapse_yield_new(YIELD_150) / SF, allow76=collapse_yield_new(YIELD_150, 7.6) / SF, round_calc=roundness(thin), round_stress=roundness(thin, 1.9),
             neck_n2=neck(56.0, thin, ty), neck_dn25=neck(28.6, thin, ty),
             f1=f1, f2=f2, share=share, door_need=(DG + GROOVE) * math.sqrt(d("door_plate_factor") * P_D / S) + CA,
             vessel=vessel, dry=vessel + FRAME_PARTS, test_chamber=vessel + CHAMBER_WATER,
             test_both=vessel + CHAMBER_WATER + JACKET_WATER,
             lags=[largest_lag(*x[1:]) for x in LAGS], ramp=ramp_difference(), limit_k=stress_limit_temperature(),
             release=100.0 / (math.pi * (DG + GROOVE) ** 2 / 4) * 1e6,
             sup=support_tolerance(2100.0), sup20=support_tolerance(2000.0), sup25=support_tolerance(2100.0, pipe=PIPE25),
             used={(c, k): door_damage(c, m, top) for c in "FG" for k, m, top in
                   (("first", 2, d("exposure_pressure")), ("revised", 3, SET_PRESSURE))},
             used_wide=door_damage("F", 3, SET_PRESSURE, DG + GROOVE),
             outside_relief=read("revised_steam", "jacket_relief_set_pressure") * 1.1 / 1000 + P_ATM,
             setting=0.0)
    v["setting"] = math.floor(100 * (v["release"] / 1000 - SENSOR)) / 100
    for name, sec in (("drawn", BAR_DRAWN), ("new", BAR_NEW)):
        v[name] = dict(equal=bar_stress(f2 / 12, sec), lost=bar_stress(f2 / 12 * share, sec),
                       lost1000=bar_stress(f1 / 12 * share, sec), step=even_step(sec, f2 / 12),
                       mass=d("steel_density") * sec[0] * sec[1] * 400 / 1e9)
    v["saddle"], v["saddle_both"] = (510 / 800 * v[k] * G / 1000 for k in ("test_chamber", "test_both"))
    v["pump_stiff"] = P_T * read("ch36", "water_test_pumped_volume") / 2 * 1000
    v["pump_doors"] = P_T * read("ch36", "water_test_pumped_volume_with_doors") / 2 * 1000
    return v


def collapse_yield_new(sy, t=T_NOM):
    """New wall of 8 mm (or t mm): inside diameter of the uncorroded shell."""
    do = DI + 2 * t
    x = t / do
    el = 2.42 * EY * x ** 2.5 / ((1 - NU ** 2) ** 0.75 * (LEN / do - 0.45 * math.sqrt(x)))
    return 2 * t / do * sy * (1 - sy / (4 * el * do / (2 * t)))


GAPS = (1.0, 2.0, 3.0, 3.5, 4.0)


def revised_life(gap):
    return root_life_years(gap, 3, SET_PRESSURE)


def report(v):
    a = v["drawn"], v["new"]
    air = air_energy(P_T, 0.101325), air_energy(P_T, P_ATM), air_energy(0.429, P_ATM)
    lines = [
        "1 SWINGS  %.0f cycles x (1 large + %.0f small) = %.0f (first count %.0f)" % (v["cycles"], v["small"], v["swings"], d("chamber_life_pressure_swings")),
        "  revised cycle, four evacuations, top %.1f kPa: %.0f x (1 large + %.0f small) = %.0f" % ((SET_PRESSURE,) + (v["cycles"], swings(4)[1], swings(4)[2])),
        "  door centre, used life x 3: first cycle F %.2f G %.2f; revised F %.2f G %.2f (F on 1012.5 mm %.2f)" % (v["used"]["F", "first"], v["used"]["G", "first"], v["used"]["F", "revised"], v["used"]["G", "revised"], v["used_wide"]),
        "2 WALL  needed with allowance: elastic %.3f, yield 150 %.3f, yield 131 %.3f mm" % (v["te"] + 1, v["ty"] + 1, v["tr"] + 1),
        "  drawing limit %.1f; thinnest corroded %.1f; thinnest plate %.2f, polished %.2f" % (v["limit"], v["thin"], v["plate"], v["plate"] - POLISH),
        "  gauge U95 %.2f: accept %.2f before and %.2f after polish; to grind %.2f, beyond polish %.2f" % (U_GAUGE, v["before"], v["after"], v["grind"], v["grind"] - POLISH),
        "  gauge U95 0.10: accept %.2f and %.2f; beyond polish %.2f" % (v["limit"] + .3, v["limit"] + .1, v["plate"] - v["limit"] - .3),
        "  allowed outside pressure: 7 mm %.4f (yield 131: %.4f), new 8 mm %.4f, 7.6 mm %.4f MPa" % (v["allow7"], v["allow7r"], v["allow8"], v["allow76"]),
        "  relief valve blowing at 330 kPa gauge, chamber empty: %.3f MPa in Herat, design %.3f; factor against collapse %.2f at 6.4 mm, %.2f at 7 mm" % (v["outside_relief"], P_EXT, collapse_yield(6.4, YIELD_150) / v["outside_relief"], collapse_yield(7.0, YIELD_150) / v["outside_relief"]),
        "  roundness at %.1f mm: calculated %.3f mm; stress at 1.9 mm %.1f MPa" % (v["thin"], v["round_calc"], v["round_stress"]),
        "    parts %.1f + %.1f; collapse %.3f; growth %.3f" % (P_EXT * (476 + v["thin"] / 2) / v["thin"], v["round_stress"] - P_EXT * (476 + v["thin"] / 2) / v["thin"], collapse(7.0) * (v["thin"] / 7) ** 2.5, 1 / (1 - P_EXT / (collapse(7.0) * (v["thin"] / 7) ** 2.5))),
        "  neck needed: N2 %.2f (drawn 13), DN25 %.2f (drawn 7) mm" % (v["neck_n2"], v["neck_dn25"]),
        "3 DOOR  force on 1000: %.2f kN; on %.1f: %.2f kN (+%.1f %%); plate needed %.2f mm" % (v["f1"] / 1e3, DG + GROOVE, v["f2"] / 1e3, 100 * (v["f2"] / v["f1"] - 1), v["door_need"]),
        "  neighbour of a lost bar: rim with guide ring %.3f, bare plate %.3f, half-half 1.5" % (v["share"], read("ch34", "door_bar_share_one_lost")),
        "  bar 40x30: equal %.1f, one lost %.1f (on 1000: %.1f) MPa, step %.3f mm, %.2f kg" % (a[0]["equal"], a[0]["lost"], a[0]["lost1000"], a[0]["step"], a[0]["mass"]),
        "  bar 50x30: equal %.1f, one lost %.1f (on 1000: %.1f) MPa, step %.3f mm, %.2f kg" % (a[1]["equal"], a[1]["lost"], a[1]["lost1000"], a[1]["step"], a[1]["mass"]),
        "  24 bars: %+.1f kg; door assembly %.0f -> %.0f kg" % (24 * (a[1]["mass"] - a[0]["mass"]), 207.3 + 67.2 + 12 * a[0]["mass"], 207.3 + 67.2 + 12 * a[1]["mass"]),
        "4 OPEN ROOT, years: " + ", ".join("%.1f mm %.4g (/3 %.3g)" % (x, root_life_years(x), root_life_years(x) / 3) for x in GAPS),
        "  revised cycle: " + ", ".join("%.1f mm %.4g (/3 %.3g)" % (x, revised_life(x), revised_life(x) / 3) for x in GAPS),
        "  first cycle as first counted, three small swings, 3.5 mm: %.2f" % root_life_years(3.5, 3),
        "5 TEST  %.3f MPa = %.2f P_d; EU least %.3f" % (P_T, P_T / P_D, 1.43 * P_D),
        "  energy: water %.0f J, water and shell %.0f J, with doors %.0f J" % (P_T ** 2 * d("chamber_volume") * 1e9 / 4400 / 1000, v["pump_stiff"], v["pump_doors"]),
        "  two doors: test day (30 mm, 200 GPa) %.0f J; old and hot (29 mm, 186 GPa) %.0f J; at 0.429 %.0f J" % (2 * door_energy(30, E_COLD, P_T), 2 * door_energy(29, EY, P_T), 2 * door_energy(30, E_COLD, .429)),
        "  centre of a door on the test day: %.2f mm" % (d("door_deflection") * P_T / P_D * (29 / 30) ** 3 * EY / E_COLD),
        "  air, all work / net of atmosphere, kJ: sea level %.0f / %.0f; Herat %.0f / %.0f; 0.429 Herat %.0f / %.0f" % (air[0] + air[1] + air[2]),
        "  jacket test, chamber open %.3f; at 10 kPa abs: Herat %.3f (%.2f x design), sea level %.3f (%.2f)" % (P_T, P_T + P_ATM - .01, (P_T + P_ATM - .01) / P_EXT, P_T + .101325 - .01, (P_T + .091325) / P_EXT),
        "6 MASS  vessel %.0f; dry machine %.0f; test, chamber full %.0f, jacket full too %.0f kg" % (v["vessel"], v["dry"], v["test_chamber"], v["test_both"]),
        "  loading-side saddle %.2f kN; jacket full too %.2f kN" % (v["saddle"], v["saddle_both"]),
        "7 JACKET  limit %.1f K -> 45 (corroded walls); sudden step, share of the step and K for 114 K:" % v["limit_k"]]
    lines += ["    %-32s %.3f  %.1f" % (x[0], y, 114 * y) for x, y in zip(LAGS, v["lags"])]
    lines += [
        "  warming at %.0f K/min with films 5000 and %.0f: %.0f K" % (RAMP, POOR_FILM, v["ramp"]),
        "  jacket without steam: collapse %.3f MPa, /3 = %.3f; room in Herat %.3f MPa, ratio %.2f" % (jacket_collapse(), jacket_collapse() / 3, P_ATM, jacket_collapse() / P_ATM),
        "  steam of a cold start: 816 kg %.1f, 1401 kg %.1f kg; four machines and mains %.0f kg" % (cold_start_steam(816.1), cold_start_steam(v["vessel"]), 4 * cold_start_steam(v["vessel"]) + 3.4),
        "  guide rings and bars, more steam a cycle: %.1f kg from 90 C, %.2f kg from 118 C" % tuple(RING_HEAT * (134 - t) / 2110.6 for t in (90, 118)),
        "8 RELEASE  100 N on 1012.5 mm: %.0f Pa; setting at most %.2f kPa with a switch of +-%.2f" % (v["release"], v["setting"], SENSOR),
        "9 PIPE  span 2.1 m: single +-%.2f, continuous +-%.2f mm; 2.0 m: +-%.2f, +-%.2f mm" % (v["sup"] + v["sup20"]),
        "  DN25 at 2.1 m: single +-%.2f, continuous +-%.2f mm" % v["sup25"],
        "  weight stress at 2.1 m, continuous / simple: DN20 %.1f / %.1f, DN25 %.1f / %.1f MPa" % tuple(weight_stress(2100, *q, c) for q in ((PIPE_OD, PIPE_WALL, PIPE_W), PIPE25) for c in (True, False)),
        "  DN25 leg for 103 MPa: %.0f mm hot day, %.0f mm cold day" % tuple(math.sqrt(3 * 200000 * 33.4 * m / 103) for m in (61.7, 72.3)),
        "10 SKID  corridor %.2f m with 0.1 m each side; longest in 2.0 m: %.2f m" % (corridor(*SKID) / 1000, longest(SKID[1], 2000.0) / 1000),
    ]
    return [y for x in lines for y in textwrap.wrap(x, 78, subsequent_indent="    ", drop_whitespace=True, replace_whitespace=False)]


def records(v):
    def rec(value, unit, note, tag="computed", source=PROGRAM, digits=None):
        return dict(value=round(value, digits) if digits is not None else value, unit=unit, note=note, tag=tag, source=source, retrieved=DAY)
    housing = "Pentair, Codeline 40E30N, drawing 518016 rev. U; Pentair, CodeLine 40S user guide 96897 rev. B"
    out = {
        "chamber_life_pressure_swings_first_cycle": rec(v["swings"], "", "first value 219850 counted the last vacuum pulse and the heating of the first cycle as two swings; they are one: 1 large + 2 small a cycle", digits=0),
        "chamber_life_pressure_swings_revised_cycle": rec(swings(4)[2], "", "four evacuations, set point 135.5 C: 1 large + 3 small a cycle; that it equals the first value 219850 is chance", digits=0),
        "door_centre_life_used_f_first_cycle": rec(v["used"]["F", "first"], "", "used share of the life with the factor 3, attached part of class F at the door centre, first cycle", digits=2),
        "door_centre_life_used_f_revised_cycle": rec(v["used"]["F", "revised"], "", "the same, revised cycle; first cycle 0.50; with pressure up to 1012.5 mm 0.65", digits=2),
        "door_centre_life_used_g_first_cycle": rec(v["used"]["G", "first"], "", "used share of the life with the factor 3, class G at the door centre: more than 1, not allowed", digits=2),
        "door_centre_life_used_g_revised_cycle": rec(v["used"]["G", "revised"], "", "the same, revised cycle; first cycle 1.25", digits=2),
        "chamber_outside_pressure_relief_open": rec(v["outside_relief"], "MPa", "chamber empty while the relief valve after the reducing valve blows at 330 kPa gauge, Herat (0.431 at sea level); the first design case is 0.4013; in the thinnest corroded wall, 6.4 mm, the factor against collapse is then 2.9 instead of 3", digits=3),
        "chamber_wall_required_revised": rec(v["ty"] + CA, "mm", "first value 7.263 was elastic collapse only; yielding (yield stress 150 MPa) asks for more; corrosion allowance included", digits=3),
        "chamber_wall_required_yield_131": rec(v["tr"] + CA, "mm", "same, with the recalled yield stress 131 MPa: thicker than the thinnest polished plate 7.5, so the plate must be ordered with 150 MPa guaranteed at 150 C", digits=2),
        "chamber_wall_drawing_limit": rec(v["limit"], "mm", "least wall after polishing on sheet 2; first value 7.3 came from 7.263", digits=1),
        "chamber_wall_thinnest_corroded": rec(v["thin"], "mm", "drawing limit minus 1 mm; first value 6.3", digits=1),
        "chamber_wall_accept_after_polish": rec(v["after"], "mm", "reading, gauge U95 0.05 mm; first value 7.4 with U95 0.1", digits=2),
        "chamber_wall_accept_before_polish": rec(v["before"], "mm", "reading in step 2, gauge U95 0.05 mm; first value 7.6 with U95 0.1", digits=2),
        "chamber_wall_grinding_reserve": rec(v["grind"], "mm", "all metal that may be taken from the thinnest plate 7.70, planned polish 0.2 included; first value 0.30", digits=2),
        "chamber_allowed_external_pressure_yield": rec(v["allow7"], "MPa", "corroded wall 7 mm, yielding counted; first value 0.5296 was elastic only", digits=4),
        "chamber_allowed_external_pressure_new_wall": rec(v["allow8"], "MPa", "new wall 8.0 mm, yielding counted", digits=4),
        "chamber_allowed_external_pressure_test_day": rec(v["allow76"], "MPa", "wall 7.6 mm, the thinnest that can stand in the jacket test, yielding counted", digits=3),
        "chamber_roundness_limit": rec(1.9, "mm", "stays: at the thinnest wall 6.4 mm the calculated limit is larger", "assumed", "drawing decision of chapter 35, checked here"),
        "chamber_roundness_calculated": rec(v["round_calc"], "mm", "radial deviation that brings the wall 6.4 mm to 115 MPa under the design outside pressure", digits=3),
        "nozzle_dn25_neck_required": rec(v["neck_dn25"], "mm", "wall of the DN25 necks, allowance included; drawn 7 mm is just short when yielding is counted: next revision 8 mm", digits=2),
        "nozzle_n2_neck_required": rec(v["neck_n2"], "mm", "drawn 13 mm is enough; bore 54 mm, corroded 56", digits=2),
        "door_pressure_diameter_revised": rec(DG + GROOVE, "mm", "outer edge of the gasket groove; first value 1000 is the middle of the groove"),
        "door_load_design_revised": rec(v["f2"] / 1000, "kN", "design pressure up to the outer edge of the groove; first value 235.62", digits=2),
        "door_thickness_required_revised": rec(v["door_need"], "mm", "same rule as the first value 28.975, on 1012.5 mm; the plate finished at 30 +-0.1 mm stays enough", digits=2),
        "door_bar_share_one_lost_guide_ring": rec(v["share"], "", "force on the bar beside a lost one / equal share, door with guide ring; bare plate 1.692 (chapter 34); half-half 1.5 is not used", digits=3),
        "door_bar_width_revised": rec(BAR_NEW[0], "mm", "next revision of sheet 4; drawn 40 mm has no reserve with one bar lost", "assumed", "decision of rulings-vessel.md"),
        "door_bar_thickness_revised": rec(BAR_NEW[1], "mm", "unchanged, so L1, slot height and gap chain stay", "assumed", "decision of rulings-vessel.md"),
        "door_bar_stress_one_lost_drawn": rec(v["drawn"]["lost"], "MPa", "bar 40 x 30, load on 1012.5 mm; above 115", digits=1),
        "door_bar_stress_one_lost_revised": rec(v["new"]["lost"], "MPa", "bar 50 x 30, load on 1012.5 mm", digits=1),
        "water_test_energy_water_and_shell": rec(v["pump_stiff"], "J", "chamber full of water between stiff covers", digits=0),
        "water_test_energy_with_doors": rec(v["pump_doors"], "J", "chamber with its two new doors, cold steel; the 33 J of chapter 34 is the water alone", digits=0),
        "door_energy_test_day": rec(2 * door_energy(30, E_COLD, P_T), "J", "two doors, 30 mm, 200 GPa; 526 J in chapter 44 is for 29 mm and 186 GPa", digits=0),
        "jacket_test_outside_pressure_open": rec(P_T, "MPa", "jacket test, chamber open to the room: below the design outside pressure 0.4013", digits=3),
        "jacket_test_outside_pressure_evacuated": rec(P_T + P_ATM - 0.01, "MPa", "jacket test, chamber at 10 kPa absolute in Herat; revised second stage of the test", digits=4),
        "jacket_test_ratio_evacuated": rec((P_T + P_ATM - 0.01) / P_EXT, "", "outside pressure of the second stage / design outside pressure", digits=3),
        "sterilizer_dry_mass": rec(v["dry"], "kg", "vessel 1401 + 410 assumed for frame, pump, valves, insulation, panel; first value 816 is shells and door plates only", digits=0),
        "vessel_water_test_mass": rec(v["test_chamber"], "kg", "vessel and water in the chamber; first value 1944 left out rings and bars", digits=0),
        "saddle_load_water_test": rec(v["saddle"], "kN", "loading-side saddle of the vessel on its frame, chamber full, jacket empty; not a load on the floor", digits=2),
        "jacket_chamber_difference_limit": rec(45.0, "K", "either direction; weld jacket - end ring at 0.85 S gives 46.4 K", "computed"),
        "jacket_lag_share_corroded": rec(v["lags"][0], "", "jacket - chamber difference / sudden step, equal and perfect films, corroded walls; no bound: with a worse film on the chamber the share is larger", digits=3),
        "jacket_lag_share_unequal_films": rec(v["lags"][3], "", "the same, new walls, films 5000 (jacket) and 1000 W/(m2 K) (chamber)", digits=2),
        "jacket_warming_rate_limit": rec(RAMP, "K/min", "largest rise of the jacket temperature in a cold start; to be proven at commissioning with two contact thermometers", "assumed", "decision of rulings-vessel.md"),
        "jacket_difference_at_warming_limit": rec(v["ramp"], "K", "steady difference at that rate with films 5000 and 200 W/(m2 K); limit 45", digits=0),
        "jacket_collapse_pressure_empty": rec(jacket_collapse(), "MPa", "corroded jacket with no steam inside; only 1.6 times the pressure of the room in Herat, not 3: vacuum breaker on the jacket", digits=3),
        "sterilizer_cold_start_steam_bound": rec(cold_start_steam(v["vessel"]), "kg", "all 1401 kg of the vessel to 134 C, upper bound; first value 21.7 is for 816 kg", digits=1),
        "door_release_force": rec(100.0, "N", "one limit for the book; 200 N in chapter 34 was an illustration", "assumed", "project decision of chapter 22"),
        "door_release_pressure": rec(v["release"], "Pa", "largest real difference chamber - room: 100 N on 1012.5 mm; first value 130 on 1000 mm was rounded to the unsafe side", digits=0),
        "door_release_setting": rec(v["setting"], "kPa", "setting of the door switch: 0.124 less its uncertainty 0.05, rounded down", digits=2),
        "guide_ring_steam_per_cycle_bound": rec(RING_HEAT * (134 - 90) / 2110.6, "kg", "upper bound of the steam that guide rings and bars take in a cycle when the doors fell to 90 C; 0.86 kg from 118 C; not in the 11.29 kg", digits=1),
        "steam_pipe_support_span": rec(2.1, "m", "largest distance, DN20 and DN25, chapter 25", "assumed", "decision of chapter 25, checked here"),
        "steam_pipe_support_tolerance": rec(3.0, "mm", "height error of every support, up or down; +-4 of chapter 39 is replaced", "assumed", "decision of rulings-vessel.md"),
        "steam_pipe_support_tolerance_calculated": rec(v["sup"][1], "mm", "limit for the continuous pipe at 2.1 m, DN20", digits=2),
        "steam_pipe_support_tolerance_calculated_dn25": rec(v["sup25"][1], "mm", "limit for the continuous pipe at 2.1 m, DN25", digits=2),
        "steam_pipe_weight_stress_dn25": rec(weight_stress(2100, *PIPE25), "MPa", "continuous pipe, 2.1 m, insulated and full of water, without metal cover; guide value 10.3; as a simple span 11.5", digits=1),
        "ro_skid_corridor_width": rec(corridor(*SKID) / 1000, "m", "skid 3.40 x 0.90 m round a right-angled corner, 0.1 m free on each side", digits=2),
        "ro_skid_longest_in_2m_corridor": rec(longest(SKID[1], 2000.0) / 1000, "m", "same margin, corridor 2.0 m", digits=2),
        "ro_housing_cleaning_hours": rec(43.0, "h/year", "log-book limit below both papers: 43.5 on the drawing of the 40E30N, 43.2 in the guide of the 40S series", "document", housing),
        "ro_housing_lowest_temperature": rec(-7.0, "C", "20 F on the maker's drawing of the 40E30N", "document", housing),
    }
    for x in GAPS:
        name = "open_root_life_%dum" % round(x * 1000)
        out[name + "_first_cycle"] = rec(root_life_years(x), "year", "butt weld open at the root in the 7 mm wall, two small swings a cycle (chapter 36 counted three); before the factor 3", digits=2)
        out[name + "_revised_cycle"] = rec(revised_life(x), "year", "the same with the revised cycle: three small swings, top 317.8 kPa absolute; before the factor 3", digits=2)
    return out


if __name__ == "__main__":
    V = values()
    bookdata.write_output(__file__, "revised_vessel", report(V))
    publish("revised_vessel", records(V))
