"""Chapter 37: every printed number and the data of the figures.

    python companion/ch37/ch37_results.py
"""
import math
import os
import textwrap

from ch37_pipe import (ALPHA, DN20, E_COLD, G, HERE, KSI, PIPES, Section, allowable, buckling_rise, code_number,
                       gas_energy, growth, leg_force, leg_length, leg_stress, line_model, miss_probability,
                       pipe_compliance, purge_volumes, read, sag, sag_slope, saturated, still_point, t_sat, wall_thickness,
                       water_state, weight, write_output)
from ch37_pipe import elbow_factor, four_span_moment
import ch37_skid as K

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
D = lambda key: read("design", key)          # noqa: E731
W = lambda key: read("revised_water", key)   # noqa: E731
V = lambda key: read("revised_vessel", key)  # noqa: E731
LEG2 = 3800.0                                # leg of the revised DN25 main, mm: 3749 of the cold day, rounded up
RUNS = (15000.0, 3500.0, 11000.0)             # route of chapter 25 after the riser of 1.3 m, mm
S_DESIGN, INSTALL = 103.0, D("room_temperature")
P_LINE, SPAN, SLOPE = 1.0, 2100.0, 0.01      # MPa gauge, mm, -
T_STEAM = saturated(p=D("generator_pressure")).t
DT = T_STEAM - INSTALL
LENGTH = 1300.0 + sum(RUNS)
MOVE1, LEG_GROWTH, MOVE2 = (growth(x, DT) for x in RUNS)
P_ATM = D("atmospheric_pressure")


def save(name, head, rows):
    with open(os.path.join(DATA, f"ch37-{name}.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(",".join(head) + "\n")
        for r in rows:
            fh.write(",".join(f"{v:.6g}" for v in r) + "\n")


def emit(name, lines):
    out = []
    for s in lines:
        out += textwrap.wrap(s, 77, subsequent_indent="      ", replace_whitespace=False) if len(s) > 78 else [s]
    write_output(__file__, name, out)


def wall():
    p_abs = P_LINE * 1000 + 101.325
    t_design = t_sat(p_abs)
    s = allowable(t_design)
    t = wall_thickness(P_LINE, DN20.od, s)
    thin = DN20.wall * 0.875
    out = [f"design 1.0 MPa gauge -> {t_design:.1f} C; S = {s:.1f} MPa (cold {16.7 * KSI:.1f})",
           f"pressure wall {t:.4f} mm; nominal {DN20.wall}; less 12.5 % = {thin:.3f} mm; ratio {thin / t:.1f}",
           f"pressure allowed by the thin wall {2 * thin * s / (DN20.od - 0.8 * thin):.1f} MPa",
           f"hoop stress at 1.0 MPa, nominal wall: {P_LINE * (DN20.od - DN20.wall) / 2 / DN20.wall:.2f} MPa"]
    for n, (od, w) in PIPES.items():
        out.append(f"  {n}: OD {od}, wall {w}, inside {od - 2 * w:.2f}, pressure wall {wall_thickness(P_LINE, od, s):.3f}")
    pr = W("high_pressure_pipe_design_pressure")
    od, w = PIPES["DN15"]
    tr = wall_thickness(pr, od, allowable(20))
    out.append(f"RO high-pressure pipe, revised design {pr} MPa, 20 C, DN15: pressure wall {tr:.3f} mm; thinnest pipe "
               f"{0.875 * w:.3f} mm; ratio {0.875 * w / tr:.1f}")
    emit("a_wall", out)


def expansion():
    sig = E_COLD * ALPHA * DT
    out = [f"steam {T_STEAM:.2f} C, rise {DT:.2f} K; line {LENGTH / 1000:.2f} m = 1.3 + 15 + 3.5 + 11",
           f"growth: first run {MOVE1:.1f} mm, leg {LEG_GROWTH:.1f}, second run {MOVE2:.1f}; both runs {MOVE1 + MOVE2:.1f}; "
           f"per metre {ALPHA * DT * 1000:.3f}",
           f"with alpha 5 % larger and 5 C: both runs {1.05 * growth(RUNS[0] + RUNS[2], T_STEAM - 5):.1f} mm",
           f"section DN20: A {DN20.area:.1f} mm2, I {DN20.inertia:.0f} mm4, Z {DN20.modulus:.1f} mm3, bore {DN20.bore:.1f} mm2",
           f"both ends held: stress {sig:.0f} MPa, force {sig * DN20.area / 1000:.1f} kN; at 200 MPa {200 * DN20.area / 1000:.1f} kN",
           f"  200 MPa reached after {200 / E_COLD / ALPHA:.1f} K"]
    for span in (1000, 2100, 3000):
        dtc = buckling_rise(DN20, span)
        out.append(f"  bows between guides {span / 1000:.1f} m apart after {dtc:.1f} K, stress {E_COLD * ALPHA * dtc:.1f} MPa, "
                   f"force {E_COLD * ALPHA * dtc * DN20.area / 1000:.2f} kN")
    emit("b_expansion", out)


def flexible_leg():
    leg, od = RUNS[1], DN20.od
    both = MOVE1 + MOVE2
    need1, need2 = (leg_length(E_COLD, od, m, S_DESIGN) for m in (MOVE1, MOVE2))
    best = leg * math.sqrt(MOVE1) / (math.sqrt(MOVE1) + math.sqrt(MOVE2))
    out = [f"corners move {MOVE1:.1f} and {MOVE2:.1f} mm; E {E_COLD:.0f} MPa, D {od} mm, design stress {S_DESIGN} MPa",
           f"allowed range 1.25 Sc + 0.25 Sh = {1.25 * allowable(20) + 0.25 * allowable(t_sat(1101.325)):.1f} MPa",
           f"  cycles: f = 6 N^-0.2: 7300 -> {6 * 7300 ** -.2:.3f}; 14600 -> {6 * 14600 ** -.2:.3f}; f=1 up to {6 ** 5} cycles",
           f"free length from the first corner to a clamp {need1:.0f} mm, from the second {need2:.0f}; sum {need1 + need2:.0f}; leg {leg:.0f}",
           f"no clamp: length needed {leg_length(E_COLD, od, both, S_DESIGN):.0f} mm; stress {leg_stress(E_COLD, od, both, leg):.1f} MPa, "
           f"force {leg_force(E_COLD, DN20, both, leg):.0f} N",
           f"best place of a clamp {best:.0f} mm from the first corner: stress {leg_stress(E_COLD, od, MOVE1, best):.0f} MPa "
           f"= {leg_stress(E_COLD, od, MOVE2, leg - best):.0f}",
           f"free length on a run (leg grows {LEG_GROWTH:.1f}): {leg_length(E_COLD, od, LEG_GROWTH, S_DESIGN):.0f} mm",
           "clamp mm | formula MPa, larger of the two sides | frame, last guides 2.1 m / 0.5 m from the corners; force on the clamp"]
    still = still_point(MOVE1, MOVE2) * leg
    for c in (500, 1000, 1500, still, 2500, 3000, None):
        a, b = (line_model(RUNS, c, g, DT)[:2] for g in (2100, 500))
        f = leg_stress(E_COLD, od, both, leg) if c is None else max(leg_stress(E_COLD, od, MOVE1, c), leg_stress(E_COLD, od, MOVE2, leg - c))
        out.append(f"  {'none' if c is None else round(c):>5} | {f:7.1f} | {a[0]:7.1f} / {b[0]:7.1f} MPa; {a[1]:7.0f} / {b[1]:7.0f} N")
    save("leg", ("clamp", "free", "tight"), [(c / 1000, *(line_model(RUNS, c, g, DT)[0] for g in (2100, 500))) for c in range(300, 3201, 100)])
    save("shape", ("s", "y"), [(i / 40 * leg / 1000, MOVE1 - both * (3 * (i / 40) ** 2 - 2 * (i / 40) ** 3)) for i in range(41)])
    out.append(f"still point of the leg: s = {still / leg:.4f}, {still:.0f} mm from the first corner")
    for g in (2100, 500):
        _, _, _, u, nodes = line_model(RUNS, None, g, DT)
        on = sorted((n[1], u[3 * i]) for i, n in enumerate(nodes) if abs(n[0] - RUNS[0]) < 1 and -1 < n[1] < leg + 1)
        y = next(p[0] + (q[0] - p[0]) * p[1] / (p[1] - q[1]) for p, q in zip(on, on[1:]) if p[1] > 0 >= q[1])
        ok = [c for c in range(300, 3201, 50) if line_model(RUNS, c, g, DT)[0] <= S_DESIGN]
        out.append(f"  frame, guides {g} mm from the corners: still at {y:.0f} mm; clamp allowed from {ok[0]} to {ok[-1]} mm")
        at = min(on, key=lambda p: abs(p[0] - 500))
        out.append(f"    the free pipe moves {at[1]:.1f} mm sideways at {at[0]:.0f} mm")
    out.append(f"  hand shape at 500 mm: {MOVE1 - both * (3 * (500 / leg) ** 2 - 2 * (500 / leg) ** 3):.1f} mm")
    for g in (500, 1000, 1500, 2100):
        out.append(f"  no clamp, last guides {g} mm from the corners: frame {line_model(RUNS, None, g, DT)[0]:.1f} MPa")
    straight = math.hypot(RUNS[0] + RUNS[2], leg)
    part = math.hypot(RUNS[0], best)
    out += [f"code number, line between the anchors: {code_number(od, growth(straight, DT), sum(RUNS) / 1000, straight / 1000):.0f} (limit 208.3)",
            f"  same, clamp at {best:.0f} mm taken as an anchor: "
            f"{code_number(od, growth(part, DT), (RUNS[0] + best) / 1000, part / 1000):.0f}; at 500 mm "
            f"{code_number(od, growth(math.hypot(RUNS[0], 500), DT), 15.5, math.hypot(15, .5)):.0f}",
            f"limit 208.3 is a bending stress 3 E 208.3e-6 = {3 * E_COLD * 208.3e-6:.0f} MPa in the corner formula",
            f"loop in a straight run of 26 m: half the move per leg: {leg_length(E_COLD, od, both / 2, S_DESIGN):.0f} mm",
            f"5 C on the day of assembly and 5 % on alpha: move {1.05 * growth(26000, T_STEAM - 5):.1f}, "
            f"length {leg_length(E_COLD, od, 1.05 * growth(26000, T_STEAM - 5), S_DESIGN):.0f}, "
            f"stress {leg_stress(E_COLD, od, 1.05 * growth(26000, T_STEAM - 5), leg):.0f}"]
    out.append("  cause: the same without the growth of the leg: " + ", ".join(
        f"guides {g} mm {line_model(RUNS, None, g, (DT, 0, DT))[0]:.0f} MPa" for g in (500, 2100)))
    out.append("warm-up, last guides 2.1 m from the corners; rise of first run, leg, second run:")
    for name, warm in (("first run hot, rest cold", (DT, 0, 0)), ("first run and leg hot", (DT, DT, 0))):
        for c in (still, 500):
            s, f = line_model(RUNS, c, 2100, warm)[:2]
            out.append(f"  {name}; clamp at {c:.0f} mm: {s:.0f} MPa, {f:.0f} N")
    out.append(f"  free sideways movement at {still:.0f} mm with only the first run hot: {MOVE1 * (1 - MOVE1 / both):.1f} mm")
    big = Section(*PIPES["DN25"])
    hard = 1.05 * growth(26000, T_STEAM - 5)
    out += [f"DN25: formula {leg_stress(E_COLD, big.od, both, leg):.0f} MPa, cold day {leg_stress(E_COLD, big.od, hard, leg):.0f}; "
            f"length {leg_length(E_COLD, big.od, both, S_DESIGN):.0f} and {leg_length(E_COLD, big.od, hard, S_DESIGN):.0f} mm",
            f"  frame, clamp at {still:.0f} mm: guides 2.1 m {line_model(RUNS, still, 2100, DT, sec=big)[0]:.0f} MPa, "
            f"0.5 m {line_model(RUNS, still, 500, DT, sec=big)[0]:.0f} MPa"]
    runs2 = (RUNS[0], LEG2, RUNS[2])
    still2 = still / leg * LEG2
    s2, f2 = line_model(runs2, still2, 2100, DT, sec=big)[:2]
    ok2 = [c for c in range(300, 3501, 50) if line_model(runs2, c, 2100, DT, sec=big)[0] <= S_DESIGN]
    out += [f"DN25 with a leg of {LEG2:.0f} mm: formula {leg_stress(E_COLD, big.od, both, LEG2):.0f} MPa, cold day "
            f"{leg_stress(E_COLD, big.od, hard, LEG2):.0f}; still point {still2:.0f} mm from the first corner",
            f"  frame, clamp there, guides 2.1 m: {s2:.0f} MPa, {f2:.0f} N; clamp allowed from {ok2[0]} to {ok2[-1]} mm"]
    branch = growth(7600, DT)
    out.append(f"branch 1, 7.6 m from the anchor: moves {branch:.1f} mm; free length DN20 "
               f"{leg_length(E_COLD, od, branch, S_DESIGN):.0f}, DN25 {leg_length(E_COLD, big.od, branch, S_DESIGN):.0f} mm")
    k = elbow_factor(DN20, 28.6)
    out.append(f"bend of radius 28.6 mm, recalled factor {k:.2f}: " + ", ".join(
        f"{v:.0f} -> {k * v:.0f}" for v in (line_model(RUNS, still, 2100, DT)[0], line_model(RUNS, still, 500, DT)[0],
                                           line_model(RUNS, 500, 2100, DT)[0])) + " MPa")
    emit("c_leg", out)


def supports():
    p = {"steel": 1.30 * G, "insulation": 1.17 * G, "water": 0.40 * G}   # kg/m of chapter 25
    w = sum(p.values())
    out = ["weights N/m: " + ", ".join(f"{k} {v:.2f}" for k, v in p.items()) + f"; sum {w:.2f}",
           "span mm | slope single / long run, mm per m | sag single / long, mm | stress w L2/8Z MPa"]
    for s in (1500, 2100, 2400, 3000, 4200):
        out.append(f"  {s} | {1000 * sag_slope(w / 1000, s, E_COLD, DN20.inertia, 'single'):.2f} / "
                   f"{1000 * sag_slope(w / 1000, s, E_COLD, DN20.inertia, 'long'):.2f} | "
                   f"{sag(w / 1000, s, E_COLD, DN20.inertia, 'single'):.2f} / {sag(w / 1000, s, E_COLD, DN20.inertia, 'long'):.2f} | "
                   f"{w / 1000 * s * s / 8 / DN20.modulus:.1f}")
    single = (24 * E_COLD * DN20.inertia * SLOPE / (w / 1000)) ** (1 / 3)
    long = (72 * math.sqrt(3) * E_COLD * DN20.inertia * SLOPE / (w / 1000)) ** (1 / 3)
    th = sag_slope(w / 1000, SPAN, E_COLD, DN20.inertia, "single")
    y = sag(w / 1000, SPAN, E_COLD, DN20.inertia, "single")
    out += [f"span at which 1:100 no longer drains: single {single:.0f} mm, long run {long:.0f} mm",
            f"sag 2.5 mm: span {(2.5 * 76.8 * E_COLD * DN20.inertia / (w / 1000)) ** .25:.0f} mm; "
            f"stress 10.3 MPa: {math.sqrt(8 * DN20.modulus * 10.3 / (w / 1000)):.0f} mm",
            f"at 2.1 m: sag slope {th:.5f}; height error allowed +-{(SLOPE - th) * SPAN / 2:.1f} mm; "
            f"with +-3 mm the least slope is {SLOPE - th - 6 / SPAN:.4f}",
            f"four or more spans: moment {four_span_moment():.4f} w L2, stress {four_span_moment() * w / 1000 * SPAN ** 2 / DN20.modulus:.1f} MPa; "
            f"sag {w / 1000 * SPAN ** 4 / (153.8 * E_COLD * DN20.inertia):.1f} mm",
            f"  in service {2.47 * G:.1f} N/m: {four_span_moment() * 2.47 * G / 1000 * SPAN ** 2 / DN20.modulus:.1f} MPa; test, no insulation {1.70 * G:.1f} N/m: "
            f"{four_span_moment() * 1.70 * G / 1000 * SPAN ** 2 / DN20.modulus:.1f} MPa",
            f"rule of the manual 4 y / L = {4 * y / SPAN:.5f}, ratio to the exact slope {4 * y / SPAN / th:.2f}",
            f"fall over 29.5 m {SLOPE * sum(RUNS):.0f} mm",
            f"heat: insulated {D('steam_main_heat_loss_per_metre'):.1f} W/m; bare h pi D dT = "
            f"{10 * math.pi * DN20.od / 1000 * DT:.0f} W/m; extra condensate per bare metre "
            f"{(10 * math.pi * DN20.od / 1000 * DT - D('steam_main_heat_loss_per_metre')) * 3.6 / saturated(p=800).hfg:.3f} kg/h"]
    big = Section(*PIPES["DN25"])
    w25 = 39.5                                  # N/m, insulated and full of water, companion/revised_vessel
    out += [f"DN25, {w25} N/m: four spans {four_span_moment() * w25 / 1000 * SPAN ** 2 / big.modulus:.1f} MPa, simple span "
            f"{w25 / 1000 * SPAN ** 2 / 8 / big.modulus:.1f} MPa"]
    out.append("with the metal cover, 0.6 mm aluminium (assumed), wool 140 kg/m3 as in chapter 25; four spans of 2.1 m:")
    for name, sec in (("DN20", DN20), ("DN25", big)):
        q = weight(sec, rho_ins=140.0, cladding=0.6, water=True)
        full = sum(q.values())
        for state, load in (("in service", full - q["water"]), ("full of water", full)):
            out.append(f"  {name} {state}: {load:.1f} N/m (cover {q['cladding']:.1f}), "
                       f"{four_span_moment() * load / 1000 * SPAN ** 2 / sec.modulus:.1f} MPa, span for 10.3 MPa "
                       f"{math.sqrt(10.3 * sec.modulus / (four_span_moment() * load / 1000)):.0f} mm")
    out += [f"height error of each support, continuous pipe (revised_vessel): DN20 +-{V('steam_pipe_support_tolerance_calculated'):.1f}, "
            f"DN25 +-{V('steam_pipe_support_tolerance_calculated_dn25'):.1f} mm"]
    emit("d_supports", out)
    rows = []
    for i in range(0, 121):
        x = i / 120 * 4.2                       # single spans of 2.1 m and 4.2 m; heights in mm
        row = [x]
        for span in (2.1, 4.2):
            q = x % span
            q_ = q * 1000
            L = span * 1000
            dip = w / 1000 * q_ * (L ** 3 - 2 * L * q_ ** 2 + q_ ** 3) / (24 * E_COLD * DN20.inertia)
            row.append(-SLOPE * 1000 * x - dip)
        rows.append(row)
    save("sag", ("x", "two", "four"), rows)


def welds():
    v = DN20.bore * 6000 / 1e6                   # litres in a spool of 6 m
    n = purge_volumes(209500, 50)
    n10 = purge_volumes(209500, 50, 10)
    out = [f"spool 6 m: {v:.2f} L; changes to 50 ppm {n:.2f}; with 10 ppm in the argon {n10:.2f}; "
           f"time at 8 L/min {n10 * v / 8:.2f} min; 70 ppm: {purge_volumes(209500, 70, 10):.2f}",
           f"after 3 changes {209500 * math.exp(-3):.0f} ppm; pushed out in one block it would take 1 change",
           f"closed branch 100 mm: L2/D = {0.1 ** 2 / 2e-5:.0f} s (D 2e-5 m2/s)",
           "random sample of 15 welds, 2 bad: chance to see none"]
    for s in (1, 2, 3, 6, 13, 14):
        out.append(f"  sample {s}: {miss_probability(15, 2, s):.3f}")
    save("purge", ("n", "clean", "ten"), [(i / 4, 209500 * math.exp(-i / 4), 10 + 209490 * math.exp(-i / 4)) for i in range(0, 53)])
    emit("f_welds", out)


def flushing():
    s = saturated(p=D("generator_pressure"))
    u, rho = D("steam_main_velocity"), 1 / s.vg
    q = rho * u * u
    uw = math.sqrt(q / 998)
    a = math.pi / 4 * (D("steam_main_inside_diameter") / 1000) ** 2
    out = [f"steam rho {rho:.3f}, u {u:.2f}: rho u2 = {q:.0f} Pa; water at the same: {uw:.2f} m/s = {uw * a * 3600:.2f} m3/h",
           f"with ratio 1.2: {uw * math.sqrt(1.2):.2f} m/s = {uw * math.sqrt(1.2) * a * 3600:.2f} m3/h",
           f"usual filling at 0.5 m/s gives ratio {998 * .25 / q:.3f}",
           f"two pulses at once 291 kg/h: rho u2 {(291 / 148) ** 2:.2f} times = {(291 / 148) ** 2 * q:.0f} Pa; the ratio falls to "
           f"{1.2 / (291 / 148) ** 2:.2f}; water for 1.2: {uw * math.sqrt(1.2) * 291 / 148:.2f} m/s = {uw * math.sqrt(1.2) * 291 / 148 * a * 3600:.1f} m3/h",
           f"line volume {a * LENGTH:.2f} L -> {a * LENGTH / 1000:.5f} m3; one change at 2.52 m3/h {a * LENGTH / 1000 / 2.52 * 3600:.0f} s"]
    peak = read("revised_steam", "steam_peak_instant_generator_outlet")   # overlap of the revised design, kg/h
    od, w = PIPES["DN25"]
    a25 = math.pi / 4 * ((od - 2 * w) / 1000) ** 2
    u25 = peak / 3600 / rho / a25
    q25 = rho * u25 ** 2
    uw25 = math.sqrt(1.2 * q25 / 998)
    out += [f"DN25, inside {od - 2 * w:.2f} mm, instant peak {peak:.0f} kg/h: steam {u25:.1f} m/s, rho u2 {q25:.0f} Pa; "
            f"water for 1.2: {uw25:.2f} m/s = {uw25 * a25 * 3600:.1f} m3/h"]
    emit("g_flush", out)


def pressure_test():
    vol = DN20.bore * 1e-6 * LENGTH / 1000                              # m3
    sh, sc = allowable(t_sat(1101.325)), allowable(20)
    pt = 1.5 * P_LINE * sc / sh
    k, b = water_state(INSTALL)
    c = pipe_compliance(DN20)
    ew = (pt * 1e6) ** 2 * vol * (k + c) / 2
    air = 1.1 * P_LINE
    ea = gas_energy((air * 1e6 + P_ATM * 1e3), P_ATM * 1e3, vol)
    es = gas_energy((pt * 1e6 + P_ATM * 1e3), P_ATM * 1e3, vol)
    swell = ((air * 1e6 + P_ATM * 1e3) / (P_ATM * 1e3)) ** (1 / 1.4)
    push = P_ATM * 1e3 * vol * (swell - 1)
    out = [f"volume {vol * 1000:.2f} L; water test 1.5 x {P_LINE} x {sc:.1f}/{sh:.1f} = {pt:.3f} MPa; air test {air:.2f} MPa",
           f"hoop stress in the water test {pt * (DN20.od - DN20.wall) / 2 / DN20.wall:.1f} MPa",
           f"water 22 C: kappa {k:.3e} 1/Pa, beta {b:.3e} 1/K; pipe {c:.3e} 1/Pa, 3 alpha {3 * ALPHA:.2e}",
           f"energy: water and pipe {ew:.1f} J (water alone {(pt * 1e6) ** 2 * vol * k / 2:.1f}); air at {air:.2f} MPa {ea / 1000:.1f} kJ; ratio {ea / ew:.0f}",
           f"  air at the pressure of the water test {es / 1000:.1f} kJ; ratio {es / ew:.0f}",
           f"  height of a 1 kg hammer: {ew / G:.2f} m; of a 75 kg person: {ea / 75 / G:.1f} m",
           f"  the air swells {swell:.1f} times and spends {push / 1000:.1f} kJ on the atmosphere; {(ea - push) / 1000:.1f} kJ are left, "
           f"ratio {(ea - push) / ew:.0f}, person falls {(ea - push) / 75 / G:.1f} m",
           "MPa/K at other temperatures: " + ", ".join(
               f"{t} C {(water_state(t)[1] - 3 * ALPHA) / (water_state(t)[0] + c) / 1e6:.2f}" for t in (5, 7, 10, 15, 22, 30)),
           f"pressure change of a full closed line: {(b - 3 * ALPHA) / (k + c) / 1e6:.3f} MPa/K (rigid pipe {b / k / 1e6:.3f})",
           f"  1 K colder: {(b - 3 * ALPHA) / (k + c) / 1e6 / pt * 100:.0f} % of the test pressure",
           f"  air line: {(air * 1000 + P_ATM) / (INSTALL + 273.15):.2f} kPa/K",
           f"water lost for a fall of 0.10 MPa: {vol * (k + c) * 1e5 * 1e6:.2f} mL",
           f"  with 1 % air left (at test pressure): {vol * .01 * 1e5 / (pt * 1e6 + P_ATM * 1e3) * 1e6:.2f} mL more"]
    emit("h_test", out)


def skid():
    L, B, H = K.SKID
    m, xg, zg = K.centre(K.PARTS)
    x1, x2 = 0.5, 2.9
    f1, f2 = K.lug_loads(m, xg, x1, x2)
    out = [f"corridor for {L} x {B} m: {K.corridor_width(L, B):.3f} m; by search {K.corridor_width_search(L, B):.3f}",
           f"  longest skid of {B} m in a corridor of 2.0 m: {2 * (2.0 * math.sqrt(2) - B):.2f} m; with 0.1 m at each side "
           f"{2 * (1.8 * math.sqrt(2) - B):.2f} m; this skid needs {K.corridor_width(L, B) + 0.2:.2f} m",
           f"room length with elements drawn at both ends: {L + 2 * (1.016 + 0.3):.2f} m",
           f"mass {m:.0f} kg, xg {xg:.3f} m (middle {L / 2}), zg {zg:.3f} m",
           f"lug pairs at {x1} and {x2}: {f1:.0f} and {f2:.0f} N; share {f1 / (f1 + f2):.3f}",
           "hook above the lugs m | angle pump end / other end | N per leg, pump / other | one leg alone, pump / other"]
    for h in (0.5, 0.95, 1.6):
        a1, a2 = K.leg_angle(h, xg - x1, B / 2), K.leg_angle(h, x2 - xg, B / 2)
        out.append(f"  {h} | {a1:.1f} / {a2:.1f} | {K.sling(f1, 2, a1):.0f} / {K.sling(f2, 2, a2):.0f} | "
                   f"{K.sling(f1, 1, a1):.0f} / {K.sling(f2, 1, a2):.0f}")
    out += [f"one quarter of the weight {m * G / 4:.0f} N",
           f"tip angle {K.tip_angle(B, zg):.1f} deg; force at 1.6 m to tip it {m * G * B / 2 / 1.6:.0f} N"]
    for k, (a, b, c) in K.PARTS.items():
        out.append(f"  {k}: {a:.0f} kg, x {b}, z {c}; m x {a * b:.1f}, m z {a * c:.1f}")
    area = math.pi / 4 * 0.102 ** 2
    q = D("first_pass_pump_flow") / 3600
    p1 = D("first_pass_feed_pressure_winter")
    stretch = 0.8 * 3153 / 1121
    out += [f"end thrust of a housing: {p1 * 1e6 * area / 1000:.2f} kN at {p1:.3f} MPa, {1.6e6 * area / 1000:.2f} kN at 1.6 MPa",
            f"housing grows {stretch:.2f} mm; free length of a DN15 connection {leg_length(E_COLD, 21.3, stretch, S_DESIGN):.0f} mm",
            f"velocity of {D('first_pass_pump_flow')} m3/h: " + ", ".join(
                f"{n} {q / (Section(*s).bore * 1e-6):.2f} m/s" for n, s in PIPES.items()),
            f"concentrate in DN15 at 0.70 m3/h: {0.7 / 3600 / (Section(*PIPES['DN15']).bore * 1e-6):.2f} m/s",
            f"chloride of the concentrate, all rejected: {D('raw_chloride') / (1 - D('first_pass_recovery')):.0f} mg/L; "
            f"TDS {D('first_pass_concentrate_tds'):.0f}",
            f"plastic pipe 3 m, 10 to 26 C: {5.4e-5 * 3000 * 16:.2f} mm; steel {ALPHA * 3000 * 16:.2f} mm",
            f"steel circuit test, first design 1.5 x 1.6 = 2.40 MPa; housing: design 2.07, factory test 2.28"]
    pr, pt = W("high_pressure_pipe_design_pressure"), W("high_pressure_pipe_test_pressure")
    out += [f"revised steel circuit: design {pr}, test {1.5 * pr:.2f} (published {pt}); end thrust {pr * 1e6 * area / 1000:.1f} kN "
            f"= {pr * 1e6 * area / G / 1000:.2f} t",
            f"  winter feed pressure, revised: {W('first_pass_feed_pressure_winter'):.2f} Herat, "
            f"{W('first_pass_feed_pressure_winter_kabul'):.2f} Kabul; suction at zero flow at most {W('pump_suction_pressure_limit')}"]
    f, p, c = D("first_pass_feed_flow"), D("first_pass_permeate_flow"), D("first_pass_concentrate_flow")
    r, u = K.closure(f, p, c, 0.02)
    out += [f"water balance {f:.4f} - {p:.4f} - {c:.4f} = {r:.4f}; u_c (2 % each) {u:.4f}; two times {2 * u:.4f} m3/h = {200 * u / f:.1f} % of the feed",
            f"  meters read 1.70, 1.22, 0.43: residual {1.70 - 1.22 - 0.43:.2f}; 1.70, 1.05, 0.50: {1.70 - 1.05 - .50:.2f}, limit {2 * K.closure(1.70, 1.05, .50, .02)[1]:.3f}",
            f"signal: 1.184 MPa on 0 to 2.5 MPa: {K.signal(1.184, 0, 2.5):.2f} mA; on 0 to 1.6: {K.signal(1.184, 0, 1.6):.2f}; "
            f"read back wrongly on 0 to 1.6: {(K.signal(1.184, 0, 2.5) - 4) / 16 * 1.6:.3f} MPa",
            f"ice: full pocket grows {(998 / 917 - 1) * 100:.1f} %; safe filling {917 / 998 * 100:.0f} %",
            f"test pack gaps: {K.gaps(K.example_pack())}"]
    emit("j_skid", out)


def examples():
    a = 1.6e-5
    b = Section(48.3, 2.77)
    ex = [f"ex carbon: DN40 10S I {b.inertia:.0f} Z {b.modulus:.0f} A {b.area:.1f} di {b.di:.2f}",
          f"  12 m, 143.6 - 20 K: {growth(12000, saturated(p=400).t - 20):.1f} mm at {saturated(p=400).t:.2f} C; leg "
          f"{leg_length(E_COLD, 48.3, growth(12000, saturated(p=400).t - 20), 103):.0f} mm",
          f"  code number with leg 2.6: {code_number(48.3, growth(math.hypot(12000, 2600), saturated(p=400).t - 20), 14.6, math.hypot(12, 2.6)):.0f}"]
    w = sum(weight(b).values())
    ex += [f"  DN40 weight {w:.1f} N/m, full of water {sum(weight(b, water=True).values()):.1f}; 1:100 single span limit {(24 * E_COLD * b.inertia * .01 / (w / 1000)) ** (1 / 3):.0f} mm",
           f"  slope 1:200, DN20: {(24 * E_COLD * DN20.inertia * .005 / (sum(weight(DN20).values()) / 1000)) ** (1 / 3):.0f} mm",
           f"  hot water 80 C from 20, 9 m DN25: {growth(9000, 60):.2f} mm, leg {leg_length(E_COLD, 33.4, growth(9000, 60), 103):.0f}",
           f"  bow: guides 1.5 m DN20 {buckling_rise(DN20, 1500):.1f} K; DN40 2 m {buckling_rise(b, 2000):.1f} K",
           f"  purge 12 m DN40 {b.bore * 12000 / 1e6:.1f} L to 50 ppm at 12 L/min: {purge_volumes(209500, 50, 10) * b.bore * 12000 / 1e6 / 12:.1f} min"]
    vt = 0.1
    ex += [f"  loop 100 L: air 1.1 MPa... E = {gas_energy(0.66e6 + P_ATM * 1e3, P_ATM * 1e3, vt) / 1000:.1f} kJ at 0.66 MPa gauge",
           f"  water 0.9 MPa: {0.9e6 ** 2 * vt * water_state(22)[0] / 2:.1f} J",
           f"  sample 4 of 20, 2 bad: {miss_probability(20, 2, 4):.3f}; 1 bad: {miss_probability(20, 1, 4):.2f}; n for 90 %: "
           + str(next(n for n in range(1, 21) if miss_probability(20, 2, n) <= .1)),
           f"  skid 4.2 x 1.0: {K.corridor_width(4.2, 1.0):.2f} m; 2.6 x 1.0 {K.corridor_width(2.6, 1.0):.2f}"]
    parts = dict(K.PARTS)
    parts["control panel"] = (40.0, 3.10, 1.35)
    m, x, z = K.centre(parts)
    ex.append(f"  panel at the other end: xg {x:.3f}, lugs {K.lug_loads(m, x, .5, 2.9)[0]:.0f} / {K.lug_loads(m, x, .5, 2.9)[1]:.0f} N")
    wet = K.PARTS | {"water": (80.0, 1.70, 1.25)}
    m, x, z = K.centre(wet)
    ex.append(f"  with 80 kg water: mass {m:.0f}, zg {z:.3f}, tip {K.tip_angle(.9, z):.1f} deg")
    ex.append(f"  kabul gauge {800 - D('atmospheric_pressure_kabul'):.0f} kPa, herat {800 - P_ATM:.0f}")
    ex.append(f"  flush 34.8 mm loop at 1.18 m/s ratio 1.2: {1.18 * math.sqrt(1.2):.2f} m/s, "
              f"{1.18 * math.sqrt(1.2) * math.pi / 4 * .0348 ** 2 * 3600:.2f} m3/h")
    thick, w4 = Section(26.7, 2.87), w / 1000
    two = [growth(x, DT) for x in (20000, 5000)]
    ex += [f"  DN40 long-run limit {(72 * math.sqrt(3) * E_COLD * b.inertia * .01 / w4) ** (1 / 3):.0f} mm",
           f"  corner distance of ex 1: {math.hypot(12, 2.6):.2f} m, growth on it {growth(1000 * math.hypot(12, 2.6), saturated(p=400).t - 20):.1f} mm",
           f"  wall 2.87: I {thick.inertia:.0f}, ratio {thick.inertia / DN20.inertia:.2f}",
           f"  PVC-U 3 m, 16 K: leg {leg_length(2800, 32, 2.59, 14):.0f} mm; steel DN25 {leg_length(E_COLD, 33.4, .77, 103):.0f}",
           f"  runs 20 and 5 m: s {still_point(*two):.3f}, {3.5 * still_point(*two):.2f} m; both {sum(two):.1f} mm; "
           f"{leg_stress(E_COLD, 26.7, sum(two), 3500):.0f} MPa",
           f"  after 4 min n {4 * 12 / 17.2:.2f}: {10 + 209490 * math.exp(-4 * 12 / 17.2):.0f} ppm",
           f"  pump shut off 1.45 MPa read on the wrong range: {1.45 / 2.5 * 1.6:.2f} MPa; 0.4 K is {0.4 * .354:.2f} MPa"]
    ex.append(f"  revised pump shut off 1.72 MPa read on the wrong range: {1.72 / 2.5 * 1.6:.2f} MPa; stop at {W('high_pressure_stop')}")
    emit("m_examples", ex)


if __name__ == "__main__":
    for part in (wall, expansion, flexible_leg, supports, welds, flushing, pressure_test, skid, examples):
        part()
