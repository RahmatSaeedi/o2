"""Every printed number of chapter 26, the plot data and the published values.

    python companion/ch26/ch26_results.py
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

import ch26_condensate as c
import steam
from bookdata import ROOT, publish, read, write_output

DATA = os.path.join(ROOT, "diagrams", "data")


def D(key):
    return read("design", key)


def R(key):
    """Revised value of the project (companion/revised_steam)."""
    return read("revised_steam", key)


P1, PA, PAK = D("generator_pressure"), D("atmospheric_pressure"), D("atmospheric_pressure_kabul")
PJ, ROOM = D("exposure_pressure"), D("room_temperature")
DI, DO = D("steam_main_inside_diameter") / 1000, 0.0267
LM, LB = D("steam_main_length"), D("steam_branch_length")
RHO, CS = D("steel_density"), D("steel_heat_capacity")
QJ = D("jacket_steam_flow")
AREA = math.pi / 4 * DI ** 2
# ---- chosen in this chapter ------------------------------------------------
CD_L, CD_V = 0.60, 0.72       # discharge coefficients: water (recalled), steam (tip sheet of the DOE)
D_MAIN, D_JACKET = 0.0020, 0.0040     # orifices of the traps, m
LEG = 0.70                    # height of the drip leg, m
START = 10.0                  # minutes of controlled warm-up of the pipes
START_J = 20.0                # minutes of controlled warm-up of a jacket
SLOPE = 0.01
ROUTE = 30.8                  # m, axis of the main along the teaching route of chapter 25
D_RET, L_RET = 0.0279, 40.0   # return header DN25, assumed length
CUP = 0.250                   # kg of cold water left in the pipe
MU_L, MU_V = 2.9e-4, 1.22e-5  # Pa s near 97 C, recalled
BULK, E_STEEL = 2.2e9, 1.95e11
WALL = 0.0021
COLD = 958.0                  # kg/m3, water near 100 C


def show(name, lines):
    out = []
    for s in lines:
        out += textwrap.wrap(s, 76, subsequent_indent="      ") or [""]
    write_output(__file__, name, out)


def table(name, head, rows):
    """Write only when the content changes, so that unchanged figures stay up to date."""
    text = "".join(",".join(f"{x:.6g}" if isinstance(x, float) else str(x) for x in r) + "\n" for r in [head, *rows])
    path = os.path.join(DATA, name)
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(path) or open(path, encoding="utf-8").read() != text:
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def load():
    s = steam.saturated(p=P1)
    m, mb = c.pipe_mass(DI, DO, LM, RHO), c.pipe_mass(DI, DO, LB, RHO)
    w, wb = c.warm_up_condensate(m, CS, ROOM, P1), c.warm_up_condensate(mb, CS, ROOM, P1)
    e = c.warm_up_condensate_early(m, CS, ROOM, P1)
    q = D("steam_main_heat_loss_per_metre")
    r, rb = c.running_condensate(q, LM, P1), c.running_condensate(q, LB, P1)
    heat = m * CS * (s.t - ROOM)
    ins = [100 * c.insulation_heat(DO / 2, DO / 2 + .04, .045, dens, 840, s.t - ROOM, START * 60, lin) / 1000 / (heat / LM)
           for dens in (60, 80, 120) for lin in (True, False)]
    bare = c.warm_up_condensate(c.pipe_mass(DI, DO, ROUTE, RHO), CS, ROOM, P1)
    js = D("chamber_shell_mass") + D("jacket_shell_mass")
    sj = steam.saturated(p=PJ)
    wj = js * CS * (sj.t - ROOM) / sj.hfg
    mean = D("steam_mean_hot_hours")
    show("a_load", [
        f"800 kPa: t {s.t:.2f} hf {s.hf:.1f} hfg {s.hfg:.1f} hg {s.hg:.1f} rho_l {1 / s.vf:.1f} rho_v {1 / s.vg:.3f}",
        f"main: steel {m:.2f} kg ({m / LM:.4f} kg/m), heat {heat:.0f} kJ, condensate {w:.4f} kg = {w / LM * 1000:.1f} g/m",
        f"  if it leaves at the metal temperature: {e:.3f} kg ({100 * (1 - e / w):.0f} % less)",
        f"  steam that fills the main {LM * AREA / s.vg:.4f} kg; volume of the main {LM * AREA * 1000:.2f} L",
        f"branch: steel {mb:.2f} kg, condensate {wb:.4f} kg; all pipes {w + 5 * wb:.2f} kg",
        f"running: main {r:.3f}, one branch {rb:.4f}, all {r + 5 * rb:.4f} kg/h; main {r * 1000 / 60:.1f} g/min",
        f"  cup of 250 g in {CUP / r * 60:.1f} min",
        f"  carry-over of 1 percent of {mean:.1f} kg/h: {.01 * mean:.2f} kg/h",
        f"warm-up in 10 min: {w / START * 60:.2f} kg/h = {w / START * 60 / r:.1f} times running; "
        f"in 5 min {w / 5 * 60:.1f} kg/h, in 30 min {w / 30 * 60:.2f}",
        f"  branch in 10 min {wb / START * 60:.2f} kg/h",
        f"insulation 40 mm in 10 min, percent of the heat of the steel (0.045 W/(m K), 0.84 kJ/(kg K), recalled), wall linear / sudden: "
        f"60 kg/m3 {ins[0]:.0f} / {ins[1]:.0f}, 80 kg/m3 {ins[2]:.0f} / {ins[3]:.0f}, 120 kg/m3 {ins[4]:.0f} / {ins[5]:.0f}",
        f"pipe alone, {ROUTE} m: steel {c.pipe_mass(DI, DO, ROUTE, RHO):.1f} kg, condensate {bare:.2f}, with insulation {bare * (1 + ins[2] / 100):.2f} kg; "
        f"40 m with insulation {w * (1 + ins[2] / 100):.2f} kg",
        f"from {steam.saturated(p=PA).t:.1f} C to {s.t:.1f} C only: {m * CS * (s.t - steam.saturated(p=PA).t) / s.hfg:.3f} kg, in 10 min "
        f"{m * CS * (s.t - steam.saturated(p=PA).t) / s.hfg * 60 / START:.1f} kg/h",
        f"after one night at 88 C a jacket and shell need {js * CS * (sj.t - 88) / sj.hfg:.1f} kg, in 20 min {3 * js * CS * (sj.t - 88) / sj.hfg:.0f} kg/h",
        f"jacket: steel {js:.1f} kg, condensate {wj:.2f} kg from {ROOM:.0f} to {sj.t:.0f} C (hfg {sj.hfg:.1f}); "
        f"in 20 min {wj / START_J * 60:.1f} kg/h; running {QJ:.3f}; ratio {wj / START_J * 60 / QJ:.0f}"])
    table("ch26-start.csv", ("minutes", "start", "running"), [(n, w / n * 60, r) for n in range(3, 61)])
    return dict(w=w, wb=wb, r=r, rb=rb, wj=wj)


def flash():
    a, k = steam.saturated(p=PA), steam.saturated(p=PAK)
    out = []
    for p in (P1, 400.0, PJ, 150.0):
        x, s = c.flash_fraction(p, PA), steam.saturated(p=p)
        v = x * a.vg + (1 - x) * a.vf
        out.append(f"{p:6.1f} kPa hf {s.hf:.1f}: x Herat {x:.4f} Kabul {c.flash_fraction(p, PAK):.4f}; volume of 1 kg "
                   f"{s.vf * 1000:.4f} -> {v * 1000:.0f} L, ratio {v / s.vf:.0f}; void {c.void_fraction(x, 1 / a.vf, 1 / a.vg):.4f}")
    x = c.flash_fraction(P1, PA)
    out += [f"{PA} kPa: t {a.t:.2f} hf {a.hf:.1f} hfg {a.hfg:.1f} vg {a.vg:.4f} rho_l {1 / a.vf:.1f} rho_v {1 / a.vg:.4f}",
            f"Kabul {PAK} kPa: t {k.t:.2f} hf {k.hf:.1f} hfg {k.hfg:.1f}",
            f"void with slip 12: {c.void_fraction(x, 1 / a.vf, 1 / a.vg, 12):.3f}",
            f"800 -> 200 kPa: x {c.flash_fraction(P1, 200):.4f}; 800 -> 400: {c.flash_fraction(P1, 400):.4f}"]
    show("b_flash", out)
    table("ch26-flash.csv", ("p", "x"), [(float(p), 100 * c.flash_fraction(p, PA)) for p in range(95, 1001, 5)])


def traps():
    s = steam.saturated(p=P1)
    v = 4 / 3 * math.pi * .03 ** 3
    net = (v / s.vf - .04) * c.G
    out = [f"float 60 mm, 40 g, arm 6: volume {v * 1e6:.1f} cm3, buoyancy {v / s.vf * c.G:.3f} N, net {net:.3f} N, on the valve {net * 6:.2f} N"]
    for d in (.002, .003, .004, .006):
        out.append(f"  seat {d * 1000:.0f} mm: opens up to {c.float_largest_pressure(v, .04, 6, d, 1 / s.vf):.0f} kPa")
    cp = steam.liquid(P1, 160).cp
    out += [f"cooling leg: cp {cp:.3f}; 15 K at 2.008 kg/h: {2.008 / 3600 * cp * 15000:.1f} W; bare 26.7 mm pipe, 10 W/(m2 K), "
            f"163 -> 22 C: {10 * math.pi * DO * 141:.0f} W/m; length {c.cooling_leg(2.008, cp, 15, 10, DO, 163, 22):.2f} m; "
            f"at 11.27 kg/h {c.cooling_leg(11.27, cp, 15, 10, DO, 163, 22):.2f} m"]
    show("c_traps", out)


def project_minutes():
    """Demand of the sterilizers on the design day, kg/h, minute by minute (project program)."""
    sys.path.insert(0, os.path.join(ROOT, "companion", "design"))
    import design_all
    return design_all.design().minutes


def capacity(ld):
    head = COLD * c.G * LEG / 1000
    s = steam.saturated(p=P1)
    out = [f"head of {LEG} m water: {head:.2f} kPa; 28 in = {28 * .0254:.3f} m -> {COLD * c.G * 28 * .0254 / 6894.76:.2f} psi"]
    for d in (.0015, .002, .0025, .003):
        out.append(f"d {d * 1000:.1f} mm: head only {c.liquid_flow(d, CD_L, COLD, head):.1f}; hot, no flashing "
                   f"{c.liquid_flow(d, CD_L, 1 / s.vf, P1 - PA):.1f}; equilibrium {c.equilibrium_flow(d, CD_L, P1, PA):.1f}; "
                   f"steam {c.equilibrium_flow(d, CD_V, P1, PA, False):.2f} kg/h")
    need = ld["w"] / START * 60
    g, pc = c.equilibrium_flux(P1, PA)
    gv, pv = c.equilibrium_flux(P1, PA, False)
    b = steam.saturated(p=pc)
    x = (s.sf - b.sf) / (b.sg - b.sf)
    h = b.hf + x * b.hfg
    out += [f"start load {need:.2f} kg/h: orifice {1000 * c.orifice_diameter(need, CD_L, COLD, head):.2f} mm; with factor 2 "
            f"{1000 * c.orifice_diameter(2 * need, CD_L, COLD, head):.2f} mm; 2 mm gives factor {c.liquid_flow(D_MAIN, CD_L, COLD, head) / need:.2f}",
            f"2 mm: area {math.pi / 4 * D_MAIN ** 2 * 1e6:.3f} mm2; G no flashing {math.sqrt(2 / s.vf * (P1 - PA) * 1000):.0f}, equilibrium "
            f"{g:.0f} at {pc:.0f} kPa, steam {gv:.0f} at {pv:.0f} kPa, kg/(m2 s)",
            f"  hot capacity / running load: {c.equilibrium_flow(D_MAIN, CD_L, P1, PA) / ld['r']:.0f}",
            f"  throat {pc:.0f} kPa: x {x:.5f}, h1-h {s.hf - h:.3f} kJ/kg, u {math.sqrt(2000 * (s.hf - h)):.1f} m/s, v {b.vf + x * (b.vg - b.vf):.6f}"]
    lvl = [c.head_for_flow(q, D_MAIN, CD_L, COLD) for q in (need, ld["w"] / 5 * 60)]
    out += [f"water level above the trap that lets the start load pass: {lvl[0]:.3f} m at {need:.1f} kg/h, {lvl[1]:.2f} m in 5 min of warm-up",
            "equilibrium flow of water saturated at the line pressure, 2 mm, kg/h: " +
            "; ".join(f"{dp:.4g} kPa {c.equilibrium_flow(D_MAIN, CD_L, PA + dp, PA):.1f}" for dp in (head, 50, 90, 95, 100, 150))]
    loss = c.equilibrium_flow(D_MAIN, CD_V, P1, PA, False)
    hours = 24 - D("sterilizer_day_start")
    cap = D("generator_capacity") * D("generators_duty")
    q15 = D("steam_peak_quarter_hour") + D("steam_line_condensate")
    minutes = project_minutes()
    out += [f"trap failed open, 2 mm: {loss:.2f} kg/h, {loss * hours:.0f} kg/d = {100 * loss * hours / D('steam_design_day'):.0f} % of the design day, "
            f"{loss * hours * D('steam_electric_energy_per_kg'):.0f} kWh/d",
            f"  busiest quarter hour {q15:.1f}; with one {q15 + loss:.1f}, two {q15 + 2 * loss:.1f}, capacity {cap:.0f} kg/h",
            f"  running shortage on the design day, 0 to 3 open traps: " + ", ".join(
                f"{c.largest_shortage([q + D('steam_line_condensate') + n * loss for q in minutes], cap):.2f}" for n in range(4)) +
            f" kg; flash reserve {D('generator_flash_reserve'):.2f} kg with the feed stopped, {R('generator_steam_reserve'):.2f} kg with the feed running",
            f"  two open traps use {100 * c.largest_shortage([q + D('steam_line_condensate') + 2 * loss for q in minutes], cap) / R('generator_steam_reserve'):.0f} % of the smaller reserve",
            "check with the tip sheet of the DOE (steam, 0.72), kg/h:"]
    for psig, d16, lb in ((15, 2, 13.7), (100, 1, 13.2), (100, 2, 52.8), (150, 2, 75.8), (150, 4, 303), (300, 4, 579)):
        mine = c.equilibrium_flow(d16 / 16 * .0254, CD_V, (psig + 14.696) * 6.894757, 101.325, False)
        out.append(f"  {psig:4d} psig {d16}/16 in: table {lb * .45359237:7.2f}  here {mine:7.2f}  {100 * (mine / lb / .45359237 - 1):+.1f} %")
    nj = ld["wj"] / START_J * 60
    out += [f"jacket trap 4 mm: head only {c.liquid_flow(D_JACKET, CD_L, COLD, head):.0f}, at 134 C equilibrium "
            f"{c.equilibrium_flow(D_JACKET, CD_L, PJ, PA):.0f} kg/h, need {nj:.1f}; factor {c.liquid_flow(D_JACKET, CD_L, COLD, head) / nj:.1f}; "
            f"failed open {c.equilibrium_flow(D_JACKET, CD_V, PJ, PA, False):.1f} kg/h",
            f"  jacket control fails open: {D('sterilizer_supply_pressure') - PA:.0f} kPa over the trap; 3 mm seat at the start "
            f"{c.liquid_flow(.003, CD_L, COLD, head):.0f} kg/h, factor {c.liquid_flow(.003, CD_L, COLD, head) / nj:.1f}",
            f"  revised supply {R('sterilizer_supply_pressure'):.0f} kPa absolute: {R('sterilizer_supply_pressure') - PA:.0f} kPa over the trap in Herat, "
            f"{R('sterilizer_supply_pressure') - PAK:.0f} in Kabul; relief valve open, 10 % over its set pressure: {1.1 * R('jacket_relief_set_pressure'):.0f} kPa",
            f"lift of 1.5 m needs {COLD * c.G * 1.5 / 1000:.1f} kPa"]
    show("d_capacity", out)
    rows = []
    for i in range(1, 91):
        dp = 8.0 * i
        p = PA + dp
        rows.append((dp, c.liquid_flow(D_MAIN, CD_L, 1 / steam.saturated(p=p).vf, dp), c.equilibrium_flow(D_MAIN, CD_L, p, PA),
                     c.equilibrium_flow(D_MAIN, CD_V, p, PA, False)))
    table("ch26-orifice.csv", ("dp", "frozen", "equilibrium", "steam"), rows)
    return loss


def drainage(ld):
    s = steam.saturated(p=P1)
    rl, rv = 1 / s.vf, 1 / s.vg
    y, u, share, re = c.drainage_depth(ld["r"], DI, SLOPE, rl, 1.6e-4)
    a, wet, top = c.segment(y, DI)
    mean = a / top
    speed = lambda q: q / 3600 / rv / AREA                                    # noqa: E731
    out = [f"water 2.008 kg/h on slope 1:100: depth {y * 1000:.2f} mm, {u:.3f} m/s, {100 * share:.2f} % of the section, Re {re:.0f}, "
           f"A {a * 1e6:.3f} mm2, wetted {wet * 1000:.2f} mm, hydraulic diameter {4 * a / wet * 1000:.2f} mm",
           f"  surface {top * 1000:.2f} mm wide, mean depth {mean * 1000:.3f} mm; by hand: u = rho g s Dh^2 / (32 mu) = "
           f"{rl * c.G * SLOPE * (4 * a / wet) ** 2 / 32 / 1.6e-4:.3f} m/s; weight along the pipe {rl * c.G * SLOPE * mean:.4f} Pa"]
    for name, flow in (("mean", D("steam_mean_hot_hours")), ("peak", D("steam_peak_minute")), ("jackets", 4 * QJ)):
        us = speed(flow)
        out.append(f"  steam {name} {flow:.1f} kg/h: {us:.2f} m/s, drag {.026 * rv * us * us / 8:.4f} Pa")
    ur = c.reversal_velocity(mean, SLOPE, .026, rl, rv)
    um = speed(D("steam_mean_hot_hours"))
    fall = math.sqrt(2 * .003 / c.G)
    leg, wed = AREA * LEG, c.wedge_volume(DI, SLOPE)
    m1, m2 = leg * rl, wed * rl
    out += [f"  steam speed that holds this depth on a counter slope: {ur:.2f} m/s, {ur * AREA * rv * 3600:.1f} kg/h; slope for the mean flow 1:"
            f"{8 * rl * c.G * mean / (.026 * rv * um * um):.1f}",
            f"  opening: water 3 mm deep falls in {1000 * fall:.0f} ms; at 1 m/s it needs {1000 * fall:.0f} mm",
            f"leg {leg * 1000:.3f} L = {m1:.3f} kg, {m1 / ld['r'] * 60:.1f} min; wedge {DI / SLOPE:.2f} m, {wed * 1000:.3f} L = {m2:.3f} kg, "
            f"{m2 / ld['r'] * 60:.1f} min; together {(m1 + m2) / ld['r'] * 60:.0f} min; half section x length {AREA * DI / SLOPE / 2 * 1000:.3f} L",
            f"  with 0.46 kg/h of carry-over {(m1 + m2) / (ld['r'] + .01 * D('steam_mean_hot_hours')) * 60:.0f} min; at the start load "
            f"{(m1 + m2) / (ld['w'] / START * 60) * 60:.1f} min; whole pipe of {ROUTE} m full after {ROUTE * AREA * rl / ld['r']:.1f} h",
            f"branch, valve closed 1 h: {ld['rb']:.3f} kg = {ld['rb'] / rl * 1000:.2f} L = {ld['rb'] / rl / AREA:.2f} m of full pipe",
            f"night: steam in {ROUTE} m of the main {ROUTE * AREA * rv * 1000:.0f} g; cold water in the leg {AREA * LEG * 998:.3f} kg; saturation at 22 C {steam.p_sat(22):.2f} kPa; "
            f"lift from the return {(PA - steam.p_sat(22)) * 1000 / 998 / c.G:.1f} m"]
    show("e_drainage", out)
    return (m1 + m2) / ld["r"] * 60


def return_line(ld, loss):
    a = steam.saturated(p=PA)
    rl, rv = 1 / a.vf, 1 / a.vg
    lines, jackets = ld["r"] + 5 * ld["rb"], 5 * QJ
    xl, xj = c.flash_fraction(P1, PA), c.flash_fraction(PJ, PA)
    vap, tot = lines * xl + jackets * xj, lines + jackets
    hot = c.equilibrium_flow(D_MAIN, CD_L, P1, PA)
    cases = [("running", tot, vap / tot), ("five jackets warming", 5 * ld["wj"] / START_J * 60, xj),
             ("one jacket warming", ld["wj"] / START_J * 60, xj),
             ("three traps blow off together", 3 * hot, xl), ("running and one trap failed open", tot + loss, (vap + loss) / (tot + loss))]
    out = [f"running: lines {lines:.3f} + jackets {jackets:.3f} = {tot:.2f} kg/h, flash {vap:.3f} kg/h, x {vap / tot:.4f}, "
           f"vapour {vap * a.vg:.2f} m3/h", f"DN25 return header, 40 m, at {PA} kPa"]
    for name, q, x in cases:
        dl, u, f = c.homogeneous_drop(q, x, D_RET, L_RET, rl, rv, MU_L)
        dv, _, fv = c.homogeneous_drop(q, x, D_RET, L_RET, rl, rv, MU_V)
        g = q / 3600 / (math.pi / 4 * D_RET ** 2)
        rel, rev = g * (1 - x) * D_RET / MU_L, g * x * D_RET / MU_V
        big = 20 if rel > 2300 and rev > 2300 else 12 if rev > 2300 else 10 if rel > 2300 else 5
        lm, pl, pv = c.lockhart_martinelli_drop(q, x, D_RET, L_RET, rl, rv, MU_L, MU_V, big)
        out += [f"* {name}: {q:.1f} kg/h, x {x:.4f}, u {u:.2f} m/s, void {c.void_fraction(x, rl, rv):.4f}, rho {c.mixture_density(x, rl, rv):.3f}, G {g:.2f}",
                f"  homogeneous {dv:.3f} to {dl:.3f} kPa (f {fv:.4f} to {f:.4f}); separate phases, C={big}: {lm:.3f} kPa",
                f"  Re liquid {rel:.0f} vapour {rev:.0f}; liquid alone {pl:.5f}, vapour alone {pv:.4f} kPa; as water only {g / rl:.4f} m/s"]
    out.append("other diameters, homogeneous model, kPa (vapour to liquid viscosity) and m/s:")
    for name, q, x in (cases[0], cases[4], cases[1]):
        for label, d in (("DN20", DI), ("DN25", D_RET), ("DN32", .0367)):
            (dv, u, _), (dl, _, _) = (c.homogeneous_drop(q, x, d, L_RET, rl, rv, mu) for mu in (MU_V, MU_L))
            out.append(f"  {name}, {label}: {dv:.2f} to {dl:.2f}, {u:.1f} m/s")
    q5 = 5 * ld["wj"] / START_J * 60
    out.append("five jackets warming together, at several jacket pressures: drop in the return, pressure difference that the traps have, kPa")
    for p in (PA + .01, 100.0, 120.0, 200.0, PJ):
        x = max(c.flash_fraction(p, PA), 1e-9)
        lo, hi = (c.homogeneous_drop(q5, x, D_RET, L_RET, rl, rv, mu)[0] for mu in (MU_V, MU_L))
        out.append(f"  {p:.0f} kPa: x {x:.4f}, {lo:.2f} to {hi:.2f}, against {p - PA + COLD * c.G * LEG / 1000:.0f}")
    lo, hi = (c.homogeneous_drop(.8 * q5, xj, D_RET, L_RET, rl, rv, mu)[0] for mu in (MU_V, MU_L))
    out.append(f"  four hot jackets press on the cold fifth: {lo:.1f} to {hi:.1f} against {COLD * c.G * LEG / 1000:.1f}")
    show("f_return", out)
    return tot


def route():
    a = steam.saturated(p=PA)
    hours = 24 - D("sterilizer_day_start")
    ml, mj = D("steam_line_condensate") * hours, D("jacket_steam_flow") * D("sterilizers_duty") * hours
    h1, hj = steam.saturated(p=P1).hf, steam.saturated(p=PJ).hf
    hf, h0 = steam.liquid(101.325, D("feed_tank_temperature")).h, steam.liquid(101.325, ROOM).h
    fl = ml * c.flash_fraction(P1, PA) + mj * c.flash_fraction(PJ, PA)
    q = (ml * (h1 - hf) + mj * (hj - hf)) / 3600
    need = D("feed_tank_heat_design_day")
    m = D("chamber_condensate_per_cycle") * (1 - D("retained_condensate_fraction"))
    h = steam.saturated(p=D("pulse_high_pressure")).hf
    lim, cw = D("drain_temperature_limit"), D("raw_water_temperature_summer")
    hl, hc = steam.liquid(101.325, lim).h, steam.liquid(101.325, cw).h
    show("g_route", [
        f"per day: lines {ml:.1f}, jackets {mj:.1f}, together {ml + mj:.1f} kg = {(ml + mj) / D('steam_design_day'):.4f} of the steam "
        f"(project {D('condensate_return_fraction')})",
        f"enthalpies: lines {h1:.1f}, jackets {hj:.1f}, feed at 90 C {hf:.1f}, at room {h0:.1f}",
        f"flash {fl:.1f} kg/d; heat above 90 C: {q:.2f} kWh/d, of it with the flash steam {fl * (a.hg - hf) / 3600:.2f}; "
        f"feed tank needs {need:.1f}: {100 * q / need:.0f} %",
        f"  electric saving {q / D('generator_electric_efficiency'):.1f} kWh/d = "
        f"{100 * q / D('generator_electric_efficiency') / D('steam_electric_energy_design_day'):.1f} % of the steam energy",
        f"1 kg returned at 90 C instead of cold make-up saves {hf - h0:.0f} kJ; per day {(ml + mj) * (hf - h0) / 3600:.1f} kWh",
        f"flash steam in the vent would lose {fl:.1f} kg of water a day",
        f"chamber drain: {m:.3f} kg per cycle at {h:.1f} kJ/kg to {lim:.0f} C with water of {cw:.0f} C (h {hl:.1f}, {hc:.1f}): "
        f"{c.quench_water(m, h, lim, cw):.2f} kg",
        f"  if all of it left at the exposure pressure ({hj:.1f} kJ/kg): {c.quench_water(m, hj, lim, cw):.1f} kg",
        f"  design day: {D('cycles_design_day') * m:.0f} kg to the drain; all cooling water of a cycle {D('exhaust_cooling_water_per_cycle')} L",
        f"1 kg of water at {a.t:.1f} C needs {c.quench_water(1, a.hf, lim, cw):.2f} kg"])
    return q


def hammer():
    rho = 998.0
    ps = steam.p_sat(ROOM)
    ls = CUP / rho / AREA
    cw = c.wave_speed(rho, BULK, DI, WALL, E_STEEL)
    dp = P1 - ps
    u0 = math.sqrt(2 * dp * 1000 / rho)
    u = c.slug_velocity(dp, rho, ls, ls, DI, .02)
    un, t = c.slug_velocity_in_time(dp, rho, ls, ls, DI, .02)
    out = [f"cup {CUP} kg: length {ls:.3f} m in {DI * 1000} mm; area {AREA * 1e6:.1f} mm2",
           f"wave speed: free {math.sqrt(BULK / rho):.0f}, in the pipe {cw:.0f} m/s; half {cw / 2:.0f}; K d/(E t) {BULK * DI / E_STEEL / WALL:.3f}",
           f"pressure over the slug {dp:.1f} kPa (steam at {ROOM:.0f} C {ps:.2f}); u without friction {u0:.2f}, f L/d {.02 * ls / DI:.3f}, with "
           f"{u:.2f}, step by step {un:.2f} m/s in {1000 * t:.0f} ms"]
    for name, k, w in (("against water, half speed", .5, cw / 2), ("against water, full speed", .5, cw),
                       ("closed valve, half speed", 1, cw / 2), ("closed valve, full speed", 1, cw)):
        j = c.joukowsky(rho, w, u, k)
        out.append(f"  {name}: {j / 1000:.2f} MPa = {j / P1:.1f} x; force {j * AREA:.2f} kN; hoop {j * DI / 2 / WALL / 1000:.0f} MPa; "
                   f"{2 * ls / w * 1000:.2f} ms")
    out.append(f"momentum of the slug {CUP * u:.2f} N s; energy {.5 * CUP * u * u:.0f} J; drop height of the cup {u * u / 2 / c.G:.0f} m")
    for p in (150.0, 200.0, 400.0):
        v = c.slug_velocity(p - ps, rho, ls, ls, DI, .02)
        out.append(f"  line at {p:.0f} kPa: u {v:.1f}, {c.joukowsky(rho, cw / 2, v, .5) / 1000:.1f} to {c.joukowsky(rho, cw, v, 1) / 1000:.1f} MPa")
    for ratio in (.5, 2, 4):
        v = c.slug_velocity(dp, rho, ls, ratio * ls, DI, .02)
        out.append(f"  bubble {ratio} times the slug: u {v:.1f}, {c.joukowsky(rho, cw / 2, v, .5) / 1000:.0f} to {c.joukowsky(rho, cw, v, 1) / 1000:.0f} MPa")
    v = c.slug_velocity(PA - ps, rho, ls * (DI / D_RET) ** 2, ls * (DI / D_RET) ** 2, D_RET, .02)
    out.append(f"  return line, open to the air ({PA} kPa): u {v:.0f}, {c.joukowsky(rho, cw / 2, v, .5) / 1000:.0f} to {c.joukowsky(rho, cw, v, 1) / 1000:.0f} MPa")
    pm = (40 + 14.696) * 6.894757
    v = math.sqrt(2 * pm * 1000 / 1000)
    s = steam.saturated(p=P1)
    out += [f"test in the report: 40 psig = {pm:.0f} kPa abs; u {v:.1f}; 0.5 x 1000 x 700 x u = {.5 * 700 * v / 1000:.1f} MPa, with 1400 "
            f"{.5 * 1400 * v / 1000:.1f}; measured largest 1430 psi = {1430 * 6.894757 / 1000:.2f} MPa",
            f"example of the report: 14.7 psia gives {math.sqrt(2 * 101325 / 1000):.1f} m/s, report 46.7 ft/s = {46.7 * .3048:.1f}",
            f"closing a valve on water at 1 m/s: {c.joukowsky(rho, cw, 1) / 1000:.2f} MPa",
            f"slug carried at 24.85 m/s: force on a bend {rho * 24.85 ** 2 * AREA:.0f} N; stopped by a valve {c.joukowsky(rho, cw, 24.85) / 1000:.0f} MPa",
            f"slope 1:100 = {math.degrees(math.atan(.01)):.2f} deg; 2.4 deg = 1:{1 / math.tan(math.radians(2.4)):.0f}; L/D main {ROUTE / DI:.0f}, "
            f"24 D = {24 * DI:.2f} m; sqrt(g d) {math.sqrt(c.G * DI):.3f} m/s = {rho * math.sqrt(c.G * DI) * AREA * 3600:.0f} kg/h",
            f"subcooling of water at 22 C under 800 kPa {s.t - 22:.0f} K; 800 kPa = {800 / 6.894757:.0f} psia; damage threshold of the "
            f"report 100 to 300 psia = {100 * 6.894757:.0f} to {300 * 6.894757:.0f} kPa",
            f"stopped by a closed valve the slug rebounds: impulse {2 * CUP * u:.1f} N s"]
    show("h_hammer", out)
    rows = []
    for i in range(0, 81):
        p = 100.0 + 10 * i
        v = c.slug_velocity(p - ps, rho, ls, ls, DI, .02)
        rows.append((p, c.joukowsky(rho, cw / 2, v, .5) / 1000, c.joukowsky(rho, cw, v, .5) / 1000, c.joukowsky(rho, cw, v, 1) / 1000))
    table("ch26-hammer.csv", ("p", "low", "mid", "high"), rows)
    return c.joukowsky(rho, cw / 2, u, .5) / 1000, c.joukowsky(rho, cw, u, 1) / 1000


def examples():
    s = steam.saturated(p=700)
    m = c.pipe_mass(.0525, .0603, 60, 7850)
    w = c.warm_up_condensate(m, .48, 15, 700)
    a = steam.saturated(p=100)
    hd = 958 * c.G * .5 / 1000
    d = c.orifice_diameter(8 * w, .6, 958, hd)
    out = [f"ex1 700 kPa t {s.t:.2f} hf {s.hf:.1f} hfg {s.hfg:.1f}; steel {m:.1f} kg; {w:.2f} kg; in 15 min {4 * w:.1f} kg/h; factor 2 {8 * w:.1f}",
           f"  head 0.5 m {hd:.2f} kPa; orifice {1000 * d:.2f} mm; flash to 100 kPa {c.flash_fraction(700, 100):.4f} (hf {a.hf:.1f} hfg {a.hfg:.1f})",
           f"  that orifice blowing steam {c.equilibrium_flow(d, .72, 700, 100, False):.1f} kg/h; running loss 45 W/m {c.running_condensate(45, 60, 700):.2f} kg/h"]
    out.append(f"  2 mm seats needed for that area: {(d / .002) ** 2:.2f}")
    cw = c.wave_speed(998, BULK, .1, .004, E_STEEL)
    out += [f"ex2 pipe 100 mm, wall 4: c {cw:.0f}; u 1.5: {c.joukowsky(998, cw, 1.5):.0f} kPa; 2L/c of 200 m {400 / cw:.3f} s; "
            f"closing in 3 s {998 * 200 * 1.5 / 3 / 1000:.0f} kPa mean"]
    s1, s2 = steam.saturated(p=1000), steam.saturated(p=150)
    x = c.flash_fraction(1000, 150)
    out += [f"ex3 500 kg/h, 1000 -> 150 kPa: hf {s1.hf:.1f} {s2.hf:.1f} hfg {s2.hfg:.1f} vg {s2.vg:.4f} x {x:.4f}; {500 * x:.1f} kg/h, "
            f"{500 * x * s2.vg:.1f} m3/h; tank at 3 m/s {1000 * math.sqrt(500 * x * s2.vg / 3600 / 3 * 4 / math.pi):.0f} mm"]
    k = steam.saturated(p=600)
    mm = c.pipe_mass(.0279, .0334, 25, 7980)
    q4, q2 = steam.saturated(p=400), steam.saturated(p=200)
    l16 = c.equilibrium_flow(.0015875, .72, P1, PA, False)
    out += [f"x1 25 m 27.9/33.4, 600 kPa, from 15 C: {mm:.2f} kg, {c.warm_up_condensate(mm, .5, 15, 600):.3f} kg (t {k.t:.2f}, hfg {k.hfg:.1f})",
            f"x2 400 kPa: Kabul {c.flash_fraction(400, PAK):.4f}, Herat {c.flash_fraction(400, PA):.4f}, hf {q4.hf:.1f}",
            f"x3 back pressure 200 kPa: {math.sqrt((800 - 200 - 90.75) / (800 - 90.75)):.3f}",
            f"x4 float 50 mm 25 g arm 5 seat 3 mm: volume {math.pi / 6 * 125:.2f} cm3; {c.float_largest_pressure(math.pi / 6 * .05 ** 3, .025, 5, .003, 897):.0f} kPa",
            f"x5 3 mm depth, 400 kPa: {c.reversal_velocity(.003, .01, .026, 1 / q4.vf, 1 / q4.vg):.2f} m/s; rho {1 / q4.vf:.1f} {1 / q4.vg:.3f}",
            f"x6 slug 1 m, bubble 0.25 m, 400 kPa: {math.sqrt(2 * 400e3 / 1000 * .25):.2f} m/s; 0.5 x 700: {.5 * .7 * math.sqrt(2 * 400e3 / 1000 * .25):.2f} MPa",
            f"x7 trap 1.59 mm failed at 800: {l16:.2f} kg/h; 3 traps 17 h 365 d {3 * l16 * 17 * .365:.0f} t, {3 * l16 * 17 * .365 * .75011:.1f} MWh",
            f"x8 5 kg from 200 kPa (hf {q2.hf:.1f}) to 60 C with 20 C: {c.quench_water(5, q2.hf, 60, 20):.2f} kg "
            f"(h60 {steam.liquid(101.325, 60).h:.1f}, h20 {steam.liquid(101.325, 20).h:.1f})",
            f"x9 void at x 0.0695, {PA} kPa: {c.void_fraction(.0695, 960.5, .5391):.4f}",
            f"x10 speed in water with 1 percent of gas bubbles at 100 kPa: {math.sqrt(100e3 / (1000 * .01 * .99)):.0f} m/s; at 800 {math.sqrt(800e3 / (1000 * .01 * .99)):.0f}"]
    show("z_examples", out)


def larger_main(ld):
    """The change to DN25 that chapter 25 asks for."""
    rl = 1 / steam.saturated(p=P1).vf
    d = 0.0279
    w = c.warm_up_condensate(c.pipe_mass(d, .0334, LM, RHO), CS, ROOM, P1)
    r = 2.27                                                    # kg/h, computed in chapter 25
    cap = c.liquid_flow(D_MAIN, CD_L, COLD, COLD * c.G * LEG / 1000)
    fill = (math.pi / 4 * d * d * LEG + c.wedge_volume(d, SLOPE)) * rl
    show("i_dn25", [f"main DN25: steel {c.pipe_mass(d, .0334, LM, RHO):.1f} kg, warm-up {w:.2f} kg; in 10 min {w / START * 60:.1f} kg/h, "
                    f"trap factor {cap / (w / START * 60):.2f}; same factor as DN20 in {START * w / ld['w']:.0f} min",
                    f"blocked trap: {fill:.2f} kg, {fill / r * 60:.0f} min",
                    f"all lines running: DN20 {D('steam_line_condensate'):.2f}, main and branches DN25 {R('steam_line_condensate'):.2f} kg/h"])


def record(value, unit, note, tag="computed", source="companion/ch26/ch26_results.py"):
    return dict(value=round(value, 4) if isinstance(value, float) else value, unit=unit, note=note, tag=tag, source=source,
                retrieved="2026-12-25")


def main():
    ld = load()
    flash()
    traps()
    loss = capacity(ld)
    fill = drainage(ld)
    tot = return_line(ld, loss)
    q = route()
    low, high = hammer()
    examples()
    larger_main(ld)
    chosen = ("assumed", "chosen in chapter 26")
    publish("ch26", {
        "main_trap_orifice": record(D_MAIN * 1000, "mm", "orifice of the drip traps on main and branches", *chosen),
        "jacket_trap_orifice": record(D_JACKET * 1000, "mm", "orifice of the trap of one jacket", *chosen),
        "drip_leg_height": record(LEG * 1000, "mm", "height of water above the trap at the start", *chosen),
        "steam_pipe_slope": record(SLOPE, "", "fall of the steam lines in the direction of flow", *chosen),
        "pipe_warm_up_time": record(START, "min", "shortest controlled warm-up of the main", *chosen),
        "steam_loss_of_open_main_trap": record(loss, "kg/h", "steam through one 2 mm trap that failed open"),
        "time_from_blocked_trap_to_full_low_end": record(fill, "min", "time until water fills the section at the low end after the end trap blocks"),
        "steam_trap_count_lines": record(8, "", "float traps with a 2 mm orifice: three on the main, one per branch", *chosen),
        "steam_trap_count_jackets": record(5, "", "float traps with a 4 mm orifice, one per jacket", *chosen),
        "return_line_nominal_size": record("DN25", "", "condensate return header", *chosen),
        "return_flow_running": record(tot, "kg/h", "condensate returned while all five jackets and all lines are hot"),
        "return_heat_above_feed_tank_design_day": record(q, "kWh/d", "heat of the returned condensate above the feed-tank temperature"),
        "hammer_pressure_low": record(low, "MPa", "pressure rise when 250 g of cold water meets a water column, half wave speed"),
        "hammer_pressure_high": record(high, "MPa", "the same against a closed valve, full wave speed"),
    })


if __name__ == "__main__":
    main()
