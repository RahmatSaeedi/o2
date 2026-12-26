"""Chapter 36: every number of the text, from ch36_weld.py and the project values.

    python companion/ch36/ch36_results.py
"""
from __future__ import annotations

import csv
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bookdata  # noqa: E402
import ch36_weld as w  # noqa: E402
import steam  # noqa: E402
from bookdata import constant, publish, read  # noqa: E402


def write_output(program, name, lines):
    bookdata.write_output(program, name, [x for s in lines for x in textwrap.wrap(s, 78, subsequent_indent='    ')])


g = lambda k: read("design", k)                                   # noqa: E731
DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")

# ---- choices of this chapter (assumed; the test coupon decides) ------------------------
VOLTS, AMPS, PASSES, OVERFILL, WIRE = 12.0, 150.0, 6, 0.10, 2.4
ROOT_V, ROOT_A, ROOT_U, ROOT_WIRE = 11.0, 110.0, 75.0, 7.5         # root pass: V, A, mm/min, mm2 of wire
FILLS = PASSES - 1                                                # fill passes; the back pass from inside comes on top
SPEED = 90.0                                                      # mm/min
Q_MAX = 1.5                                                       # kJ/mm, arc energy
W_PLATE_MIN, INTERPASS, T_SHOP, COUPON = 0.30, 150.0, 20.0, 300.0
T_FILL = 100.0                                                    # C, seam just before a fill pass
T = g("chamber_wall_nominal")
GAP, ANGLE = read("ch35", "weld_root_gap"), read("ch35", "weld_groove_angle")
L1, L2, L3 = (read("ch35", k) for k in ("chamber_long_seam_length", "chamber_ring_seam_length", "jacket_ring_seam_length"))
# mass per cent: Cr, Ni, Mo, C, N, Nb, Cu
PLATE_A = (16.8, 10.2, 2.10, 0.020, 0.045, 0, 0)                  # teaching certificate
PLATE_B = (16.47, 11.37, 2.05, 0.02, 0.093, 0, 0.25)              # published plate (maroufkhani2023)
FILLER = (18.6, 12.0, 2.60, 0.015, 0.040, 0, 0)                   # teaching certificate of the wire


def net(speed, eta=w.ETA):
    """J/m that enter the work at speed in mm/min."""
    return w.heat_input(VOLTS, AMPS, speed / 60000, eta)


def deposit():
    """mm2 of wire in one fill pass; the root pass carries less."""
    return (w.v_area(T, GAP, ANGLE) * (1 + OVERFILL) - ROOT_WIRE) / FILLS


def root_net(eta=w.ETA):
    return w.heat_input(ROOT_V, ROOT_A, ROOT_U / 60000, eta)


def fastest(eta=w.ETA, wire=None):
    """Speed (mm/min) at which the melted area is just the deposit / (1 - W_PLATE_MIN)."""
    need, lo, hi = (wire or deposit()) / (1 - W_PLATE_MIN), 60.0, 220.0
    for _ in range(11):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if w.melted_area(eta * VOLTS * AMPS, m / 60000, T / 1000, T_FILL) > need else (lo, m)
    return (lo + hi) / 2


def groove():
    a = w.v_area(T, GAP, ANGLE)
    d = deposit()
    wire = math.pi / 4 * WIRE ** 2
    area = w.melted_area(w.ETA * VOLTS * AMPS, SPEED / 60000, T / 1000, T_FILL)
    out = ["groove V %.2f mm2; double V %.2f; with 10 %% overfill %.2f; per fill pass %.2f mm2"
           % (a, w.double_v_area(T, GAP, ANGLE), a * 1.1, d),
           "W1: filler %.3f kg, wire %.1f m of %.1f mm" % (a * 1.1 * L1 * w.RHO / 1e9, a * 1.1 * L1 / wire / 1000, WIRE),
           "wire speed at %.0f mm/min: %.0f mm/min" % (SPEED, d * SPEED / wire),
           "one pass in one go: melt %.1f J/mm, arc power at 90 mm/min and efficiency 1/e: %.0f W, %.0f A at 12 V"
           % (a * 1.1 / .7 * w.E_VOL, a * 1.1 / .7 * w.E_VOL * math.e / w.ETA * 1.5, a * 1.1 / .7 * w.E_VOL * math.e / w.ETA * 1.5 / 12),
           "arc time W1, root and fills %.0f min" % (FILLS * L1 / SPEED + L1 / ROOT_U),
           "root pass: melted %.1f mm2 from 20 C, %.1f with arc efficiency 0.70; wire at most %.2f and %.2f, chosen %.1f mm2, wire speed %.0f mm/min"
           % (ROOT_MELT := w.melted_area(w.ETA * ROOT_V * ROOT_A, ROOT_U / 60000, T / 1000, T_SHOP),
              ROOT_WEAK := w.melted_area(.70 * ROOT_V * ROOT_A, ROOT_U / 60000, T / 1000, T_SHOP),
              .7 * ROOT_MELT, .7 * ROOT_WEAK, ROOT_WIRE, ROOT_WIRE * ROOT_U / wire),
           "melted area at %.0f mm/min: %.1f mm2, plate share %.2f" % (SPEED, area, 1 - d / area)]
    write_output(__file__, "a_groove", out)
    return area


def heat():
    q = net(SPEED)
    out = ["mean properties: k %.2f W/(m K), c %.0f J/(kg K), rho c %.3f MJ/(m3 K), a %.2f mm2/s, melt %.3f J/mm3"
           % (w.K, w.C, w.RC / 1e6, w.A_TH * 1e6, w.E_VOL),
           "arc power %.0f W, into the plate %.0f W; per mm %.3f kJ, net %.3f kJ" % (VOLTS * AMPS, w.ETA * VOLTS * AMPS, q / w.ETA / 1e6, q / 1e6),
           "limits: thick plate 1/e = %.3f -> %.1f mm2; thin plate %.3f -> %.1f mm2"
           % (1 / math.e, q / 1000 / math.e / w.E_VOL, math.sqrt(2 / math.pi / math.e), q / 1000 * math.sqrt(2 / math.pi / math.e) / w.E_VOL)]
    rows = []
    for u in (60, 75, 90, 100, 110, 120, 140, 160, 200):
        a = w.melted_area(w.ETA * VOLTS * AMPS, u / 60000, T / 1000, T_FILL)
        rows.append((u, net(u) / w.ETA / 1e6, a, a * w.E_VOL / (net(u) / 1000)))
        out.append("speed %3.0f mm/min: arc %.3f kJ/mm, melted %.1f mm2, melting efficiency %.3f" % rows[-1])
    need = deposit() / (1 - W_PLATE_MIN)
    slow, fast = VOLTS * AMPS * 60 / 1000 / Q_MAX, fastest()
    out += ["needed melted area %.2f mm2" % need, "slowest %.1f, fastest %.1f mm/min" % (slow, fast),
            "fastest with arc efficiency 0.70: %.1f; 0.84: %.1f" % (fastest(.70), fastest(.84))]
    lim = lambda em, ea: em * ea * VOLTS * AMPS * 60 / w.E_VOL / need          # noqa: E731
    four = (w.v_area(T, GAP, ANGLE) * 1.1 - ROOT_WIRE) / 4
    out += ["fastest with melting efficiency 0.16: %.1f; with 0.16 and arc 0.70: %.1f" % (lim(.16, w.ETA), lim(.16, .70)),
            "four fill passes: %.2f mm2 each, fastest %.0f, weak arc %.0f, both errors %.0f" % (four, fastest(wire=four), fastest(.70, four), lim(.16, .70) * need / (four / .7))]
    p = w.ETA * 78 * 15
    model = w.melted_area(p, 500 / 60000, .004, T_SHOP) * w.E_VOL / (p * 60 / 500)
    a75, a90 = (w.melted_area(w.ETA * VOLTS * AMPS, u / 60000, T / 1000, T_FILL) for u in (75, 90))
    out += ["published test 78 A 15 V 500 mm/min 4 mm: model %.3f against about 0.16, ratio %.2f" % (model, model / .16),
            "melted area divided by that ratio: %.1f at 75, %.1f at 90 mm/min" % (a75 * .16 / model, a90 * .16 / model)]
    for y, xi in ((3.5, -1.4), (4.0, -1.8)):
        terms = [w.field(w.ETA * VOLTS * AMPS, SPEED / 60000, xi / 1000, y / 1000, 0, T / 1000, 0, k) for k in (0, 1, 12)]
        out.append("point %.1f mm beside, %.1f mm behind: rise %.0f alone, %.0f with two mirrors, %.0f all; molten needs %.0f K" % ((y, -xi) + tuple(terms) + (w.H_MELT / w.C - (T_FILL - 25),)))
    write_output(__file__, "b_heat", out)
    with open(os.path.join(DATA, "ch36-speed.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["u", "arc", "melted"])
        c.writerows([["%.0f" % r[0], "%.4f" % r[1], "%.3f" % r[2]] for r in rows])
    return slow, fast


def times():
    q, t = net(SPEED), T / 1000
    out = ["limit thickness 900-480 from 100 C: %.1f mm" % (w.limit_thickness(q, 900, 480, 100) * 1000)]
    tot = {}
    for t0 in (20.0, T_FILL, INTERPASS):
        thin, thick = w.cooling_thin(q, t, 900, 480, t0), w.cooling_thick(q, 900, 480, t0)
        tot[t0] = thin
        out.append("start %3.0f C: thin %.1f s, thick %.1f s, field %.1f s" % (t0, thin, thick, w.cooling_field(w.ETA * VOLTS * AMPS, SPEED / 60000, t, 900, 480, t0)))
    one = w.cooling_thin(root_net(), t, 900, 480, INTERPASS)
    every = FILLS * tot[INTERPASS] + 2 * one
    out += ["five fill passes from 150 C: %.0f s = %.1f min" % (FILLS * tot[INTERPASS], FILLS * tot[INTERPASS] / 60),
            "root or back pass %.1f s; all seven passes %.0f s = %.1f min = %.3f h" % (one, every, every / 60, every / 3600),
            "margin: 3 h / that = %.1f; 0.1 h / that = %.2f" % (10800 / every, 360 / every)]
    for al in (0, 8, 15):
        out.append("start of W1 before passes 2 to 6, loss %2d W/(m2 K): " % al + ", ".join("%.0f" % w.start_of_seam(q, t, L1 / SPEED * 60, n, al, T_SHOP) for n in range(1, 6)) + " C")
    wait = w.wait_thin(q, t, INTERPASS, T_SHOP)
    out += ["cool to 150 C: %.0f s = %.1f min; coupon %.0f mm takes %.0f s, W1 %.0f s" % (wait, wait / 60, COUPON, COUPON / SPEED * 60, L1 / SPEED * 60),
            "wait on the coupon %.0f s" % (wait - COUPON / SPEED * 60),
            "coupon 300 mm wide, no loss: +%.0f K per pass; chamber shell +%.1f K" % (q / 1000 / (w.RC / 1e9 * T * 300), q / 1000 / (w.RC / 1e9 * T * math.pi * 958)),
            "peak on the far face: %.0f C" % w.peak(w.ETA * VOLTS * AMPS, SPEED / 60000, 1e-6, t, t, T_FILL)]
    for y in (3, 4, 5, 6, 8, 10, 15):
        out.append("peak %2d mm from the axis, upper face: %.0f C" % (y, w.peak(w.ETA * VOLTS * AMPS, SPEED / 60000, y / 1000, 0, t, T_FILL)))
    write_output(__file__, "c_times", out)
    with open(os.path.join(DATA, "ch36-cycle.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["t", "y4", "y6", "y10"])
        for k in range(-30, 241):
            s = k * 0.5
            c.writerow(["%.1f" % s] + ["%.1f" % w.field(w.ETA * VOLTS * AMPS, SPEED / 60000, -SPEED / 60000 * s, y, 0, t, T_FILL, 20) for y in (.004, .006, .010)])


def eq(x):
    cr, ni, mo, c, n, nb, cu = x
    return w.equivalents(cr, ni, mo, c, n, nb, cu)


# Edges of the sensitized region (hours, C) read by eye from Bruemmer 1988, figure 71(b)
TTS = {"high": [(1000, 710), (300, 750), (50, 800), (15, 825), (5, 848), (.5, 845), (.13, 820), (.1, 811)],
       "highlow": [(.1, 750), (.6, 700), (2.7, 650), (16, 600), (120, 555), (1000, 510)],
       "low": [(1000, 675), (100, 735), (15, 758), (5, 748), (3.2, 735), (2.9, 712), (3.2, 695), (10, 648), (32, 605), (1000, 522)]}


def curves():
    for name, pts in TTS.items():
        with open(os.path.join(DATA, "ch36-tts-%s.csv" % name), "w", newline="\n") as fh:
            fh.write("h,T\n" + "".join("%g,%g\n" % p for p in pts))
    for fn, (a, b) in w.WRC.items():
        k = (b - a) / 4
        with open(os.path.join(DATA, "ch36-fn%d.csv" % fn), "w", newline="\n") as fh:
            fh.write("x,y\n" + "".join("%.3f,%g\n" % (a + k * (y - 11), y) for y in (10.5, 16.5)))
    with open(os.path.join(DATA, "ch36-mode.csv"), "w", newline="\n") as fh:
        fh.write("x,y\n" + "".join("%g,%g\n" % p for p in w.MODE))


def metal(area):
    wp = 1 - deposit() / area
    out = []
    pts = []
    for name, x in (("plate A", PLATE_A), ("plate B", PLATE_B), ("wire", FILLER),
                    ("weld A", w.mix(FILLER, PLATE_A, wp)), ("weld B", w.mix(FILLER, PLATE_B, wp)),
                    ("weld A +0.06 N", tuple(v + (.06 if i == 4 else 0) for i, v in enumerate(w.mix(FILLER, PLATE_A, wp))))):
        a, b = eq(x)
        pts.append((name, a, b))
        out.append("%-15s Cr_eq %.3f Ni_eq %.3f ratio %.3f FN %.1f ferrite first %s" % (name, a, b, a / b, w.ferrite(a, b), w.ferrite_first(a, b)))
    out.append("plate share %.3f" % wp)
    for a, b, f in ((18.83, 12.45, 3.2), (20.30, 13.60, 4.6), (20.04, 13.39, 4.3)):
        out.append("check: %.2f %.2f printed FN %.1f, read %.1f" % (a, b, f, w.ferrite(a, b)))
    write_output(__file__, "d_metal", out)


def gas():
    v_ch, v_tr = g("chamber_volume") * 1000, 0.040 * 0.015 * L1       # litres (trough 40 x 15 mm)
    n = w.purge_volumes(.209, 100e-6)
    out = ["volume changes to 100 ppm: %.2f" % n,
           "trough %.2f L: %.2f min at 10 L/min; chamber %.0f L: %.1f h, %.1f m3 argon" % (v_tr, n * v_tr / 10, v_ch, n * v_ch / 600, n * v_ch / 1000),
           "air leak that alone gives 100 ppm: %.1f mL/min in 10 L/min" % (100e-6 / .209 * 10000),
           "chamber with 10 L/min argon let in: 19.5 %% after %.1f min; after 60 min %.1f %%" % (v_ch / 10 * math.log(20.9 / 19.5), 20.9 * math.exp(-600 / v_ch))]
    write_output(__file__, "e_gas", out)


def shape():
    dt = constant("proof_strength_316l_minimum") / w.EY / constant("thermal_expansion_austenitic_steel")
    r = (g("chamber_inside_diameter") + T) / 2
    s, s0 = w.shrinkage(net(SPEED), T), w.shrinkage(root_net(), T)
    out = ["temperature step that yields a held strip: %.1f K" % dt, "shrinkage per pass %.3f mm; root or back pass %.3f; root and five fills %.2f, with the back pass %.2f mm; with alpha 2.2e-5 %.2f mm" % (s, s0, s0 + FILLS * s, 2 * s0 + FILLS * s, (2 * s0 + FILLS * s) * 2.2e-5 / w.ALPHA_HOT),
           "diameter change %.2f mm" % ((2 * s0 + FILLS * s) / math.pi),
           "strain of the rolled plate %.2f %%" % (100 * T / (2 * r))]
    for p in (170, 280):
        out.append("proof %d MPa: roll to radius %.1f instead of %.1f mm" % (p, w.roll_radius(r, T, p), r))
    a = math.tan(math.radians(ANGLE / 2))
    top, k = GAP + 2 * T * a, w.ALPHA_HOT * (w.T_MELT - 20)
    out.append("free angle %.4f rad = %.2f deg; over a 300 mm template %.2f mm" % (k * (top - GAP) / T, math.degrees(k * (top - GAP) / T), k * (top - GAP) / T * 300 / 4))
    write_output(__file__, "f_shape", out)


def root_life(tc, r, depth, big, small, m):
    """Cycles until failure of a wall tc with a root open by `depth`: one large swing and m small swings a cycle."""
    f = w.root_factor(tc, depth)
    return 1 / (1 / w.swings_to_failure(f * big * r / tc) + m / w.swings_to_failure(f * small * r / tc))


def flaws():
    """First cycle: its last pulse runs on into the heating, so it belongs to the large swing (chapter 34).
    Revised cycle: four evacuations, every pulse falls back to the low pressure; higher set point."""
    big = (g("exposure_pressure") - g("pulse_low_pressure")) / 1000
    small = (g("pulse_high_pressure") - g("pulse_low_pressure")) / 1000
    tc = T - g("chamber_corrosion_allowance")
    r = g("chamber_inside_diameter") / 2 + 1 + tc / 2
    n, m = g("chamber_life_cycles"), g("vacuum_pulses") - 1
    big_r = (read("revised_steam", "operating_set_pressure") - g("pulse_low_pressure")) / 1000
    m_r = read("revised_steam", "steam_pulses_per_cycle")
    out = ["pressure swings %.4f and %.4f MPa; hoop range %.2f MPa in %.0f mm" % (big, small, big * r / tc, tc),
           "cycles in 20 years %.0f = %.0f a year" % (n, n / 20),
           "first cycle: 1 large and %.0f small swings; revised cycle: 1 large (%.4f MPa) and %.0f small" % (m, big_r, m_r)]
    for a in (0, .5, 1, 1.5, 2, 2.5, 3, 3.5, 4):
        f = w.root_factor(tc, a)
        life, rev = root_life(tc, r, a, big, small, m), root_life(tc, r, a, big_r, small, m_r)
        y, yr = life / (n / 20), rev / (n / 20)
        out.append("root %.1f mm open: factor %.3f, range %.1f MPa, life %.3g cycles = %.4g years (/3 %.3g); revised cycle %.4g years (/3 %.3g), %.0f %% less"
                   % (a, f, f * big * r / tc, life, y, y / 3, yr, yr / 3, 100 * (1 - yr / y)))
    write_output(__file__, "g_flaws", out)
    with open(os.path.join(DATA, "ch36-root.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["a", "factor", "years"])
        for k in range(0, 41):
            a = k / 10
            c.writerow(["%.1f" % a, "%.4f" % w.root_factor(tc, a), "%.5g" % (root_life(tc, r, a, big, small, m) / (n / 20))])


def examination():
    mu = constant("mass_attenuation_iron_100kev") * w.RHO / 1e4       # cm2/g -> 1/mm
    total = L1 + 2 * L2 + 2 * L1 + 2 * L3
    ch = L1 + 2 * L2
    out = ["mu %.4f per mm; through 8 mm %.4f" % (mu, math.exp(-mu * 8)),
           "pore 1 mm: %.3f" % w.contrast(mu, 1),
           "gap 0.02 x 3 mm: along the beam %.3f; tilted 30 deg path %.3f mm, %.4f" % (w.contrast(mu, w.slab_path(.02, 3, 0)), w.slab_path(.02, 3, 30), w.contrast(mu, w.slab_path(.02, 3, 30))),
           "geometric blur 2 mm source, 8 mm to film, 700 mm: %.3f mm" % (2 * 8 / 700),
           "seams %.0f mm; chamber %.0f mm = %.1f pieces of 150 mm" % (total, ch, ch / 150),
           "two spots of 150 mm: %.2f %% of all seams" % (100 * 300 / total),
           "one flaw of 10 mm in W1, one film: %.3f" % ((150 + 10) / L1)]
    for p in (.02, .05, .10):
        out.append("bad share %.2f: two pieces find it with %.3f; 95 %% needs %.0f pieces" % (p, w.found(p, 2), math.ceil(math.log(.05) / math.log(1 - p))))
    write_output(__file__, "h_examination", out)


def finish(hand_over):
    v, pt = g("chamber_volume"), g("chamber_test_pressure")
    p0 = 101.325
    f = lambda p, t: steam.liquid(p, t).v                             # noqa: E731
    comp = 1 - f(p0 + pt * 1000, 20) / f(p0, 20)
    r = (g("chamber_inside_diameter") + T) / 2
    grow = w.shell_growth(pt, r, T)
    a, td = g("door_gasket_diameter") / 2, g("door_thickness_nominal")
    doors = 2 * w.door_volume(pt, a, td) / 1e6
    litres = (comp + grow) * v * 1000                               # stiff temporary covers
    air = 1 - p0 / (p0 + pt * 1000)
    hand_over(litres, litres + doors)                               # first: revised_vessel.py reads these two
    accept, low = read("revised_vessel", "chamber_wall_accept_after_polish"), T - 0.3   # drawing limit 7.4 + gauge 0.05
    out = ["required %.3f, first value %.3f; may be removed from the thinnest plate: %.2f - %.2f = %.2f mm" % (read("revised_vessel", "chamber_wall_required_revised"), g("chamber_wall_required"), low, accept, low - accept),
           "bend test, former 4 t: strain %.1f %%; former 2 t: %.1f %%" % (100 * w.bend_strain(8, 32), 100 * w.bend_strain(8, 16))]
    warm = f(p0 + pt * 1000, 21) / f(p0 + pt * 1000, 20) - 1 - 3 * constant("thermal_expansion_austenitic_steel")
    gas = (p0 + pt * 1000) * v / .4 * (1 - (p0 / (p0 + pt * 1000)) ** (.4 / 1.4))
    out += ["water squeezed %.3e = %.3f L; shell grows %.3e = %.3f L" % (comp, comp * v * 1000, grow, grow * v * 1000),
            "door bow %.2f mm; two doors %.3f L; pump in %.3f L with stiff covers, %.3f L with the doors" % (w.door_bow(pt, a, td), doors, litres, litres + doors),
            "one litre of trapped air takes %.3f L; hoop stress in the test %.1f MPa" % (air, pt * r / T),
            "stored energy: full of water %.0f J, with the two doors %.0f J; full of air %.0f kJ" % (pt * 1e6 * litres / 1000 / 2, pt * 1e6 * (litres + doors) / 1000 / 2, gas),
            "1 K colder: %.3e x volume = %.3f L, pressure falls by %.3f MPa, with the doors %.3f; 0.02 MPa needs %.2f K" % (warm, warm * v * 1000, warm * v * 1000 / litres * pt, warm * v * 1000 / (litres + doors) * pt, .02 / (warm * v * 1000 / litres * pt))]
    with open(os.path.join(DATA, "ch36-pump.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["p", "full", "air"])
        for k in range(0, 27):
            q = pt * k / 26
            c.writerow(["%.4f" % q, "%.4f" % (litres * k / 26), "%.4f" % (litres * k / 26 + 1 * (1 - p0 / (p0 + q * 1000)))])
    write_output(__file__, "i_test", out)


def main():
    area = groove()
    slow, fast = heat()
    curves()
    times(); metal(area); gas(); shape(); flaws(); examination()                    # noqa: E702

    def hand_over(stiff, doors):
        rec = lambda v, u, n, t="computed", s="companion/ch36/ch36_results.py": dict(value=float("%.5g" % v), unit=u, note=n, tag=t, source=s, retrieved="2026-12-25")  # noqa: E731
        q = "decision of the weld procedure draft, chapter 36; the test coupon decides"
        publish("ch36", {
            "weld_travel_speed": rec(SPEED, "mm/min", "fill passes of W1, 8 mm 316L, TIG 150 A 12 V", "assumed", q),
            "weld_travel_speed_slowest": rec(slow, "mm/min", "arc energy 1.5 kJ/mm"),
            "weld_travel_speed_fastest": rec(fast, "mm/min", "melted area just enough for 30 % plate share"),
            "weld_arc_energy": rec(VOLTS * AMPS * 60 / SPEED / 1000, "kJ/mm", "V I / u, without arc efficiency"),
            "weld_interpass_temperature": rec(INTERPASS, "C", "highest seam temperature before the next pass", "assumed", q),
            "weld_passes_8mm": rec(PASSES, "passes", "root and five fill passes of W1 to W3; one back pass from inside comes on top", "assumed", q),
            "weld_shrinkage_estimate": rec(FILLS * w.shrinkage(net(SPEED), T) + 2 * w.shrinkage(root_net(), T), "mm", "estimated shortening across W1, root, five fills and back pass"),
            "water_test_pumped_volume": rec(stiff, "L", "water pumped into the full chamber up to the test pressure, stiff temporary covers, no air left"),
            "water_test_pumped_volume_with_doors": rec(doors, "L", "as before, with the two real doors in place of the covers")})
    finish(hand_over)


if __name__ == "__main__":
    main()
