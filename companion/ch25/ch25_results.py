"""Chapter 25: every printed number, the plot data and the values for other chapters.

    python companion/ch25/ch25_results.py
"""
from __future__ import annotations

import math
import os

from ch25_steam_line import (INSIDE, PIPES, after_valve, area, critical_ratio, darcy_drop, exponent, flux, heat_loss,
                             most, most_steps, nozzle, nozzle_power, outlet, outlet_steps, pipe_inertia, pipe_mass, pipe_state)
from ch25_day import before_valve, day_flow, end_velocity, generator_pressure, pulse_alone, worst_pulse
from bookdata import ROOT, constant, publish, read, write_output
from steam import saturated, throttle, vapour, wet

DATA = os.path.join(ROOT, "diagrams", "data")
D = lambda key: read("design", key)
P1, PLOW, PSUP = D("generator_pressure"), D("generator_pressure_low"), D("sterilizer_supply_pressure")
LM, LB = D("steam_main_length"), D("steam_branch_length")
QM, QB, QJ = D("steam_main_flow"), D("steam_branch_flow"), D("jacket_steam_flow")
ROOM, INS = D("room_temperature"), D("steam_pipe_insulation") / 1000
KI, HO = D("insulation_conductivity"), D("outside_film_coefficient")
G0 = constant("standard_gravity")
E_MOD = constant("youngs_modulus_austenitic_steel") * 1e9
ALPHA = constant("thermal_expansion_austenitic_steel")
PROOF = constant("proof_strength_316l_en")
PATM = D("atmospheric_pressure")
CD = 0.8                       # discharge coefficient of the open valve, assumed
CHI0 = 0.99                    # dryness at the generator outlet, as in companion/design
RUN = {"rise": 1.3, "A": 15.0, "B": 3.5, "C": 11.0}      # centre line of the main, m, invented
RELIEF = 900.0                 # kPa abs, generator safety valve, assumed in chapter 23
FALL = 0.10                    # fall allowed before the reducing valve, share of the gauge pressure (HTM 01-01 C, 3.8)
WOOL = 140.0                   # kg/m3, mineral wool (opened data sheet)
LAYOUTS = (("DN20", "DN20"), ("DN25", "DN20"), ("DN25", "DN25"), ("DN32", "DN25"))      # main, branch
STRESS = 100.0                 # MPa, stress chosen for the expansion leg, assumed


def save(name, header, rows):
    """Write a data file for a figure; an unchanged file is left alone, so figures stay fresh."""
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, f"ch25-{name}.csv")
    text = "\n".join([",".join(header)] + [",".join(f"{x:.6g}" for x in r) for r in rows]) + "\n"
    if os.path.exists(path) and open(path, encoding="utf-8").read() == text:
        return
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def far_end(flow, dn, p, branch=QB, dnb="DN20"):
    """Pressure at the end of the main and before the valve of the farthest sterilizer."""
    p2 = outlet(flow, INSIDE[dn] / 1000, LM, p)
    p3 = outlet(branch, INSIDE[dnb] / 1000, LB, p2) if p2 else None
    return p2, p3


def loads():
    hot = [q for q in D("steam_hourly_profile") if q > 0]
    jackets = D("sterilizers_duty") * QJ
    one = QM - QB
    return dict(jackets=jackets, mean=sum(hot) / len(hot), hour=max(hot), peak=QM,
                two=2 * QB + one / 3 * 2, three=3 * QB + one / 3, four=4 * QB)


def main():
    s1 = saturated(p=P1)
    dm, db = INSIDE["DN20"] / 1000, INSIDE["DN20"] / 1000
    q = loads()
    (over, p_over), (_, p_end) = worst_pulse(3)
    (over2, p_over2), (_, p_end2) = worst_pulse(2)
    floor = P1 - FALL * (P1 - PATM)          # lowest pressure before the valve by the guide

    o = ["flow in the main, kg/h"] + [f"  {k:9s}{v:9.2f}" for k, v in q.items()]
    halves = day_flow()
    hot = [x for x in halves if x]
    wh = sum(x * x for x in hot) / sum(hot)
    prof = [x for x in D("steam_hourly_profile") if x]
    o += [f"  largest half minute {max(halves):.2f} (last heating {D('steam_heating_mass') / D('heating_time') * 60:.2f} on top of the peak minute)",
          f"mean {sum(hot) / len(hot):.2f}; weighted by the steam of every half minute {wh:.1f}, of every hour {sum(x * x for x in prof) / sum(prof):.1f}"]
    o += [f"peak minute minus one branch {QM - QB:.3f} = 3 jackets {3 * QJ:.3f}",
          "", f"800 kPa: t {s1.t:.2f} C  vg {s1.vg:.5f}  rho {1 / s1.vg:.3f}  hfg {s1.hfg:.1f}"]
    show("a_flows", o)
    save("demand", ["h", "q"], [[h + 0.5, v] for h, v in enumerate(D("steam_hourly_profile")) if v])

    o = ["velocity at the start of the main (dry steam, 800 kPa), m/s", "   DN    d mm   mean      hour      peak     drop peak kPa/100 m"]
    for dn in ("DN15", "DN20", "DN25", "DN32", "DN40"):
        d = INSIDE[dn] / 1000
        o.append(f"  {dn} {INSIDE[dn]:6.1f} " + " ".join(f"{pipe_state(q[k], d, P1)[0]:8.2f} " for k in ("mean", "hour", "peak"))
                 + f"{darcy_drop(QM, d, 100, P1):9.1f}")
    need = math.sqrt(4 * QM / 3600 * s1.vg / (math.pi * D("steam_velocity_limit"))) * 1000
    v4 = saturated(p=PSUP).vg
    need4 = math.sqrt(4 * QB / 3600 * v4 / (math.pi * D("steam_velocity_limit"))) * 1000
    o += [f"needed inside diameter at 25 m/s: {need:.2f} mm; after the valve (400 kPa, vg {v4:.4f}) {need4:.2f} mm"]
    for dn in ("DN20", "DN25", "DN32"):
        o.append(f"  after the valve {dn}: {flux(QB, INSIDE[dn] / 1000) * v4:.1f} m/s")
    show("b_velocity", o)

    u, re, f = pipe_state(QM, dm, P1)
    G, B = flux(QM, dm), P1 * 1000 * s1.vg
    p2, p3 = far_end(QM, "DN20", P1)
    st = outlet_steps(QM, dm, LM, P1, n=300)
    ub, reb, fb = pipe_state(QB, db, p2)
    x = darcy_drop(QM, dm, LM, P1) / P1
    o = [f"main: G {G:.2f} kg/(m2 s)  u {u:.3f} m/s  Re {re:.4g}  f {f:.5f}",
         f"  viscosity {G * dm / re:.4e} Pa s; B = P1 v1 = {B:.0f} J/kg; fL/2d = {f * LM / 2 / dm:.3f}",
         f"  Darcy, density of the start {darcy_drop(QM, dm, LM, P1):.2f} kPa (project {D('steam_main_pressure_drop'):.3f}); X = {x:.4f}",
         f"  friction only 1-sqrt(1-2X): {P1 * (1 - math.sqrt(1 - 2 * x)):.2f} kPa; with acceleration {P1 - p2:.2f} kPa",
         f"  small steps with steam tables: {P1 - st[0]:.2f} kPa, dryness at the end {st[1]:.4f}",
         f"  end of the main {p2:.1f} kPa, velocity there {G * saturated(p=p2).vg:.2f} m/s",
         f"branch: u {ub:.2f} m/s f {fb:.5f}; drop {p2 - p3:.2f} kPa from {p2:.1f} (project, from 800: {D('steam_branch_pressure_drop'):.3f})",
         f"  own value from 800: {darcy_drop(QB, db, LB, P1):.3f}; velocity at the valve {flux(QB, db) * saturated(p=p3).vg:.2f} m/s",
         f"before the valve {p3:.1f} kPa; total fall {P1 - p3:.1f} kPa = {100 * (P1 - p3) / P1:.2f} % of 800",
         f"guide: 10 % of the gauge pressure {P1 - PATM:.1f} = {FALL * (P1 - PATM):.1f} kPa, so at least {floor:.1f} kPa before the valve; fall from 800 is {100 * (P1 - p3) / (P1 - PATM):.1f} % of gauge",
         f"end of the pulse on the design day, three generators: {p_end:.1f} kPa, main {far_end(QM, 'DN20', p_end)[0]:.1f}, valve {far_end(QM, 'DN20', p_end)[1]:.1f}, fall {100 * (P1 - far_end(QM, 'DN20', p_end)[1]) / (P1 - PATM):.1f} % of gauge",
         *_rough(dm),
         f"P v of saturated steam: 800 {P1 * s1.vg:.2f}, {p3:.0f} {p3 * saturated(p=p3).vg:.2f}, 400 {PSUP * v4:.2f} kJ/kg"]
    show("c_drop", o)
    rows = []
    for i in range(41):
        L = max(1e-6, i * LM / 40)
        rows.append([L, outlet(QM, dm, L, P1), P1 - x * P1 * L / LM, outlet(q["two"], dm, L, P1) or float("nan"),
                     outlet(QM, INSIDE["DN25"] / 1000, L, P1)])
    save("profile", ["x", "peak", "linear", "two", "dn25"], rows)

    # valve
    n = exponent(P1)
    top = nozzle(p3, PSUP, 0.97)
    o = [f"n of the isentrope from 800 kPa, dry steam: {n:.4f}; critical ratio {critical_ratio(n):.4f}",
         f"  at 730 kPa: G steam tables {nozzle(730, 100)[0]:.1f}, power law "
         f"{nozzle_power(730, saturated(p=730).vg, 0.1, exponent(730)):.1f}, Napier {51.5 / 3600 * 0.45359237 / 0.0254 ** 2 / 6894.757 * 730e3:.1f} kg/(m2 s)",
         f"  constant G/P1: {nozzle(P1, 100)[0] / P1:.4f} kg/(s m2 kPa)",
         f"speed in the throat {_throat(730):.0f} m/s; limit sqrt(B) {math.sqrt(B):.0f} m/s"]
    areas = {}
    for name, p in (("peak, 800 at the generator", p3), ("peak, 650 at the generator", far_end(QM, "DN20", PLOW)[1])):
        g, r = nozzle(p, PSUP, 0.97)
        a = QB / 3600 / (CD * g)
        areas[name] = a
        o.append(f"{name}: before the valve {p:.1f}, 400/p {PSUP / p:.3f}, critical {r:.3f}, G {g:.0f}, "
                 f"area {a * 1e6:.1f} mm2, diameter {math.sqrt(4 * a / math.pi) * 1000:.2f} mm")
    chosen = math.pi / 4 * 0.0095 ** 2
    full = lambda p, pb=PSUP: 3600 * CD * chosen * nozzle(p, pb, 0.97)[0]
    for p in (p3, 562.2):
        o.append(f"  wet steam 0.97 at {p:.0f} kPa: v = 0.97 vg = {0.97 * saturated(p=p).vg:.4f} m3/kg, n {exponent(p, 0.97):.4f}, "
                 f"power law G {nozzle_power(p, wet(p, 0.97).v, PSUP / p, exponent(p, 0.97)):.0f}")
    o += [f"chosen opening 9.5 mm, area {chosen * 1e6:.1f} mm2; fully open passes {full(p3):.0f} kg/h at {p3:.0f} kPa, {full(P1):.0f} at 800",
          f"needed pressure for 143 kg/h: open valve passes {full(520):.0f} at 520, {full(515):.0f} at 515 kPa",
          f"safety valve after it: {full(RELIEF):.0f} kg/h from {RELIEF:.0f} kPa; 360 kPa absolute = {360 - PATM:.0f} gauge in Herat, {360 - D('atmospheric_pressure_kabul'):.0f} in Kabul; 400 kPa absolute = {PSUP - PATM:.1f} kPa gauge in Herat, "
          f"{PSUP - D('atmospheric_pressure_kabul'):.1f} in Kabul; chamber design {1000 * D('chamber_design_pressure'):.0f} kPa gauge"]
    for chi in (0.95, 0.96, 0.97, 0.98, 0.985, 0.99, 1.0):
        t = after_valve(p3, chi, PSUP)
        o.append(f"  dryness before {chi:.3f} -> after " + (f"{t.chi:.4f}" if t.chi is not None else f"superheat {t.superheat:.1f} C")
                 + f"; expanded to {PATM} kPa: superheat {throttle(p3, PATM, chi1=chi).superheat:.1f} C")
    a, b = saturated(p=p3), saturated(p=PSUP)
    lowest = (wet(PSUP, D("supply_dryness")).h - a.hf) / a.hfg
    o.append(f"window before the valve: {lowest:.4f} (gives 0.97 after) to {(b.hg - a.hf) / a.hfg:.4f} (gives dry steam)")
    sat = saturated(p=PATM)
    h25 = vapour(PATM, sat.t + 25).h
    o.append(f"  25 C of superheat at {PATM} kPa: hg {sat.hg:.1f}, cp {(h25 - sat.hg) / 25:.3f}, h {h25:.1f}: dryness before the valve at most {(h25 - a.hf) / a.hfg:.4f}")
    c4 = (vapour(PSUP, saturated(p=PSUP).t + 10).h - saturated(p=PSUP).hg) / 10
    o.append(f"  cp just above saturation at 400 kPa {c4:.2f} kJ/(kg K)")
    o.append(f"  {p3:.1f} kPa: hf {a.hf:.1f} hfg {a.hfg:.1f}; 400 kPa: hf {b.hf:.1f} hfg {b.hfg:.1f} hg {b.hg:.1f}")
    show("d_valve", o)
    save("nozzle", ["r", "g"], [[r / 100, nozzle(730, 730 * r / 100)[0]] for r in [*range(10, 100, 3), 99.0, 99.8]])

    # heat loss and dryness
    do = 0.0267                       # m, outside diameter as in the project
    w = heat_loss(do, INS, s1.t, ROOM, KI, HO)
    r2 = do / 2 + INS
    ts = ROOM + w / (HO * 2 * math.pi * r2)
    doe = 285e6 * 1055.06 / (8760 * 3600 * 100 * 0.3048)
    tdoe, troom = saturated(p=(150 + 14.696) * 6.894757).t, (75 - 32) / 1.8
    hb = doe / (math.pi * 0.0334 * (tdoe - troom))
    bare = hb * math.pi * do * (s1.t - ROOM)
    length = LM + D("sterilizers_total") * LB
    o = [f"insulated DN20: {w:.3f} W/m (project {D('steam_main_heat_loss_per_metre'):.3f}); surface {ts:.1f} C; ln(r2/r1)/k {math.log(r2 / (do / 2)) / KI:.3f}, 1/(h r2) {1 / HO / r2:.3f} m K/W",
         f"bare 1 inch, 150 psig, DOE table: {doe:.0f} W/m at {tdoe:.1f} C -> coefficient {hb:.1f} W/(m2 K); our bare pipe {bare:.0f} W/m, saved {100 * (1 - w / bare):.0f} %",
         f"mean temperature of the insulation {(s1.t + ts) / 2:.0f} C; all lines {length:.0f} m: {w * length:.0f} W, {w * length * 3.6 / s1.hfg:.3f} kg/h (project {D('steam_line_condensate'):.4f})",
         f"main alone {w * LM:.0f} W, {w * LM * 3.6 / s1.hfg:.3f} kg/h; one bare metre more = {(bare - w) / w:.1f} m of insulated pipe",
         "thickness mm  W/m"]
    for i in (0, 10, 20, 30, 40, 50, 60, 80, 100):
        o.append(f"  {i:4d}  {heat_loss(do, i / 1000, s1.t, ROOM, KI, HO if i else hb):8.2f}")
    e = lambda i: heat_loss(do, i / 1000, s1.t, ROOM, KI, HO) * length * 17 * 365 / 1e6
    o.append(f"energy of the lines, 17 h a day: 40 mm {e(40):.1f}, 60 mm {e(60):.1f} MWh a year")
    save("insulation", ["mm", "w"], [[i, heat_loss(do, i / 1000, s1.t, ROOM, KI, HO)] for i in range(5, 101, 5)])
    o += ["dryness at the end of the main, water moving with the steam", "   flow   loss kJ/kg   hand     steps"]
    rows = []
    for k in ("jackets", "mean", "hour", "peak"):
        o.append(f"  {q[k]:7.2f} {w * LM * 3.6 / q[k]:8.1f} {dryness(q[k], w, dm):9.4f} {outlet_steps(q[k], dm, LM, P1, CHI0, w, 300)[1]:9.4f}")
    for i in range(33):
        fl = 6 * (150 / 6) ** (i / 32)
        rows.append([fl, dryness(fl, w, dm)])
    save("dryness", ["q", "chi"], rows)
    lo, hi = 20.0, 140.0
    lowest = (wet(PSUP, D("supply_dryness")).h - saturated(p=p3).hf) / saturated(p=p3).hfg
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if dryness(mid, w, dm) > lowest else (mid, hi)
    o.append(f"flow that gives {lowest:.4f}: {lo:.1f} kg/h; above it {100 * sum(1 for x in hot if x > lo) / len(hot):.0f} % of the hot time, "
             f"{100 * sum(x for x in hot if x > lo) / sum(hot):.0f} % of the steam")
    real = sum(RUN.values())
    o.append(f"with the real length {real:.1f} m: main condenses {w * real * 3.6 / s1.hfg:.2f} kg/h, busiest hour {dryness(q['hour'], w * real / LM, dm):.4f}, jackets {dryness(q['jackets'], w * real / LM, dm):.3f}")
    need_in = (q["jackets"] + w * LM * 3.6 / s1.hfg) / CHI0
    o.append(f"jackets fed with their {q['jackets']:.2f} kg/h of dry steam: {need_in:.2f} kg/h enter, dryness {dryness(need_in, w, dm):.3f}")
    o.append(f"jackets need {q['jackets']:.2f} kg/h, lines condense {w * length * 3.6 / s1.hfg:.2f}: ratio {w * length * 3.6 / s1.hfg / q['jackets']:.2f}")
    show("e_heat", o)

    # water film
    rl = 1 / s1.vf
    o = ["shear of the steam on the wall, f rho u^2 / 8, against weight of a layer on slope 1:100"]
    for k in ("jackets", "hour", "peak"):
        uu, _, ff = pipe_state(q[k], dm, P1)
        tau = ff / s1.vg * uu * uu / 8
        o.append(f"  {k:8s} u {uu:6.2f} m/s  tau {tau:8.4f} Pa  layer held {1000 * tau / (rl * G0 * 0.01):8.3f} mm")
    o.append(f"  liquid density {rl:.1f} kg/m3")
    # cold start and expansion
    m = pipe_mass("DN20")
    dt = s1.t - ROOM
    warm = m * LM * D("steel_heat_capacity") * dt / s1.hfg
    o += [f"steel {m:.4f} kg/m, {m * LM:.2f} kg; warm-up steam of the main {warm:.4f} kg (project {D('steam_main_warm_up_condensate'):.4f})",
          f"  steam that fills it {area(dm) * LM / s1.vg:.4f} kg; per metre {warm / LM * 1000:.1f} g"]
    for r in (5, 10, 20):
        o.append(f"  with {r} kg/h: {warm / r * 60:.1f} min, front {r / 3600 / (warm / LM) * 1000:.0f} mm/s")
    o += [f"free expansion {ALPHA * dt * 1000:.3f} mm/m; restrained stress {E_MOD * ALPHA * dt / 1e6:.0f} MPa (proof strength {PROOF:.0f})"]
    a_s = m / D("steel_density")
    EI = E_MOD * pipe_inertia("DN20")
    o += [f"  section {a_s * 1e6:.1f} mm2, force {E_MOD * ALPHA * dt * a_s / 1000:.1f} kN; EI {EI:.0f} N m2; Euler, built-in 2.7 m {4 * math.pi ** 2 * EI / 2.7 ** 2 / 1000:.1f} kN"]
    da, dc = ALPHA * dt * RUN["A"], ALPHA * dt * RUN["C"]
    dl = da + dc
    leg = math.sqrt(3 * E_MOD * 0.02667 * dl / (STRESS * 1e6))
    o += [f"runs {RUN}: sum {sum(RUN.values()):.1f} m; expansion {da * 1000:.1f} + {dc * 1000:.1f} = {dl * 1000:.1f} mm",
          f"  leg for {STRESS:.0f} MPa {leg:.2f} m; stress with {RUN['B']} m {3 * E_MOD * 0.02667 * dl / RUN['B'] ** 2 / 1e6:.0f} MPa",
          f"  the same runs in DN25: stress {3 * E_MOD * 0.0334 * dl / RUN['B'] ** 2 / 1e6:.0f} MPa, leg for {STRESS:.0f} MPa {math.sqrt(3 * E_MOD * 0.0334 * dl / (STRESS * 1e6)):.2f} m; DN32 {math.sqrt(3 * E_MOD * 0.04216 * dl / (STRESS * 1e6)):.2f} m",
          f"  branch 1, 7.6 m from the anchor, moves {7.6 * ALPHA * dt * 1000:.0f} mm; free length of a DN20 branch {math.sqrt(3 * E_MOD * 0.02667 * 7.6 * ALPHA * dt / (STRESS * 1e6)):.1f} m, DN25 {math.sqrt(3 * E_MOD * 0.0334 * 7.6 * ALPHA * dt / (STRESS * 1e6)):.1f} m",
          f"  force of the leg {12 * EI * dl / RUN['B'] ** 3:.0f} N"]
    # sag
    dw = 0.0267 + 2 * INS
    wi = WOOL * math.pi / 4 * (dw ** 2 - 0.0267 ** 2)
    wt = 1000 * area(dm)
    load, hot = (m + wi + wt) * G0, (m + wi) * G0
    o += [f"weight per metre: steel {m:.2f} insulation {wi:.2f} test water {wt:.2f} kg/m"]
    for span in (2.1, 2.7, 3.5):
        o.append(f"  span {span} m, with water: sag {5 * load * span ** 4 / 384 / EI * 1000:.1f} mm, end slope 1:{1 / (load * span ** 3 / 24 / EI):.0f}; "
                 f"steam only: 1:{1 / (hot * span ** 3 / 24 / EI):.0f}")
    o.append(f"  largest span for end slope 1:100 with water {(0.01 * 24 * EI / load) ** (1 / 3):.2f} m, steam only {(0.01 * 24 * EI / hot) ** (1 / 3):.2f} m")
    k_eq = (LM - sum(RUN.values())) * f / dm
    o.append(f"fittings allowed: {LM - sum(RUN.values()):.1f} m = K {k_eq:.1f} (f {f:.4f})")
    vb = saturated(p=p2).vg
    o.append(f"one unit of K costs {flux(QM, dm) ** 2 * s1.vg / 2000:.2f} kPa in the DN20 main, {flux(QB, dm) ** 2 * vb / 2000:.2f} in a DN20 branch, {flux(QB, 0.0279) ** 2 * vb / 2000:.2f} in a DN25 branch")
    show("f_mechanics", o)

    # cases
    peak_open = full(P1 - 30) + 3 * QJ + D("steam_heating_mass") / D("heating_time") * 60
    p145, q145 = pulse_alone(3)
    cases = [("jackets", q["jackets"], P1), ("peak minute", QM, P1), ("overlap", over, p_over), ("end of pulse", QM, p_end),
             ("overlap, 2 gen", over2, p_over2), ("end, 2 gen", QM, p_end2), ("pulse alone", q145, p145), ("peak, low", QM, PLOW),
             ("two", q["two"], P1), ("two, low", q["two"], PLOW), ("three", q["three"], P1), ("four", q["four"], P1), ("open valve", peak_open, p_over)]
    o = [f"pressure before the farthest valve; at least {floor:.1f} kPa in normal work, 520 in failures",
         "case            kg/h   P gen  " + "".join(f"{m + '/' + b_:>12s}" for m, b_ in LAYOUTS)]
    for name, fl_, p in cases:
        got = [before_valve(fl_, m, b_, p, QJ if name == "jackets" else QB)[1] for m, b_ in LAYOUTS]
        o.append(f"{name:14s} {fl_:6.1f} {p:7.1f}  " + "".join(f"{x:12.1f}" if x else "     no pass" for x in got))
    o.append("velocity at the end of the main, m/s: DN20, DN25, DN32")
    for name, fl_, p in cases[1:9]:
        o.append(f"{name:14s} " + "".join(f"{end_velocity(fl_, m, p):9.1f}" for m in ("DN20", "DN25", "DN32")))
    o.append(f"velocity at the start, overlap: " + " ".join(f"{pipe_state(over, INSIDE[m] / 1000, p_over)[0]:.1f}" for m in ("DN20", "DN25", "DN32")))
    o.append("margin of DN25/DN25, kPa before the valve: as designed; friction + 20 %; K 10 in the branch; both")
    for name, fl_, p in (("overlap", over, p_over), ("end of pulse", QM, p_end), ("pulse alone", q145, p145), ("two, low", q["two"], PLOW)):
        o.append(f"  {name:13s}" + "".join(f"{before_valve(fl_, 'DN25', 'DN25', p, rough_factor=ff, extra_k=kk)[1]:9.1f}" for ff, kk in ((1, 0), (1.2, 0), (1, 10), (1.2, 10))))
    o.append(f"  DN32/DN25, overlap, both: {before_valve(over, 'DN32', 'DN25', p_over, rough_factor=1.2, extra_k=10)[1]:.1f}")
    for dn in ("DN20", "DN25", "DN32"):
        for p in (P1, PLOW):
            top_, pe = most(INSIDE[dn] / 1000, LM, p)
            o.append(f"{dn} largest flow from {p:.0f}: {top_:.0f} kg/h, end pressure {pe:.0f}")
    o.append(f"DN20 largest flow from 800 with steam tables and the energy balance: {most_steps(dm, LM, P1):.0f} kg/h")
    reserve = lambda k: k * D("generator_water_content") * (s1.hf - saturated(p=PLOW).hf) / D("generator_heat_per_kg")
    for k in ("two", "three"):
        for gen in (2, 3):
            short = (q[k] + D("steam_line_condensate") - gen * D("generator_capacity")) / 60 * D("pulse_time")
            o.append(f"{k} pulses, {gen} generators: shortage {short:.2f} kg, reserve {reserve(gen):.2f} kg")
    o.append(f"  hf {s1.hf:.1f} at 800, {saturated(p=PLOW).hf:.1f} at 650; heat per kg {D('generator_heat_per_kg'):.1f} kJ")
    pv = before_valve(q["two"], "DN25", "DN25", PLOW)[1]
    o.append(f"  open valve 9.5 mm at {pv:.0f} kPa passes {full(pv):.0f} kg/h")
    for dn, dout in (("DN20", 0.0267), ("DN25", 0.0334), ("DN32", 0.04216)):
        ww = heat_loss(dout, INS, s1.t, ROOM, KI, HO)
        steam_in = (q["jackets"] + ww * LM * 3.6 / s1.hfg) / CHI0
        wk = pipe_mass(dn) * LM * D('steel_heat_capacity') * dt / s1.hfg
        o.append(f"{dn}: loss {ww:.2f} W/m, condensate of the main {ww * LM * 3.6 / s1.hfg:.2f} kg/h, warm-up {wk:.2f} kg = {wk * 6:.0f} min at 10 kg/h, "
                 f"steel {pipe_mass(dn) * LM:.0f} kg; jackets only {dryness(q['jackets'], ww, INSIDE[dn] / 1000):.3f}, jackets fed {dryness(steam_in, ww, INSIDE[dn] / 1000):.3f}")
    w25 = heat_loss(0.0334, INS, s1.t, ROOM, KI, HO)
    o.append(f"five DN25 branches: steel {pipe_mass('DN25') * 5 * LB:.0f} instead of {pipe_mass('DN20') * 5 * LB:.0f} kg; all lines in DN25 condense {w25 * length * 3.6 / s1.hfg:.2f} kg/h")
    show("g_cases", o)
    fl = []
    for i in range(0, 121):
        qq = 5 * i + 0.01
        fl.append([qq] + [before_valve(qq, m, b_, P1, min(qq, QB))[1] or float("nan") for m, b_ in (LAYOUTS[0], LAYOUTS[2], LAYOUTS[3])])
    save("sizes", ["q", "dn20", "dn25", "dn32"], fl)

    sheet()
    examples()
    a3 = before_valve(QM, "DN25", "DN25", P1)[1]
    row = lambda v, u_, note: dict(value=float(f"{v:.5g}"), unit=u_, note=note, tag="computed",
                                   source="companion/ch25/ch25_results.py", retrieved="2026-12-25")
    publish("ch25", {
        "pressure_before_valve_peak_minute": row(p3, "kPa abs", "steam pressure before the reducing valve of the farthest sterilizer, peak minute, main DN20, 800 kPa at the generator"),
        "pressure_before_valve_peak_minute_main_dn25": row(a3, "kPa abs", "the same with main and branches DN25 (accepted in the revised design)"),
        "pressure_before_valve_lowest_design_day_dn20": row(before_valve(over, "DN20", "DN20", p_over)[1], "kPa abs", "lowest pressure before the farthest valve on the design day, half minute of 203 kg/h, three generators, main and branches DN20"),
        "pressure_before_valve_lowest_design_day_dn25": row(before_valve(over, "DN25", "DN25", p_over)[1], "kPa abs", "the same with main and branches DN25 (accepted in the revised design); the guide asks for 729 in Herat"),
        "main_velocity_at_end_peak_minute": row(G * saturated(p=p2).vg, "m/s", "velocity at the end of the DN20 main, peak minute"),
        "main_largest_flow_dn20": row(most(dm, LM, P1)[0], "kg/h", "largest flow a DN20 main of 40 m can pass from 800 kPa"),
        "line_condensate_to_jacket_steam_ratio": row(w * length * 3.6 / s1.hfg / q["jackets"], "", "condensate of all lines / steam to the four hot jackets when no load runs"),
        "pipe_free_expansion_per_metre": row(ALPHA * dt * 1000, "mm/m", "free expansion of the steel main from room temperature to 170.4 C"),
        "main_expansion_leg_length": row(leg, "m", "offset leg needed for the two straight runs of the invented route, 100 MPa"),
        "reducing_valve_full_open_flow": row(full(RELIEF), "kg/h", "steam through the failed-open reducing valve (9.5 mm, coefficient 0.8) from 900 kPa abs, the setting of the generator safety valve; duty of the safety valve after it"),
        "low_pressure_line_nominal_size_mm": row(32, "mm", "nominal size of the line after the reducing valve at 25 m/s"),
    })
    revised(full, dl)             # last: revised_steam itself reads a value published above


def _rough(d):
    """Fall of the main for three roughnesses (drawn tube, commercial steel, corroded)."""
    import ch25_steam_line as c
    keep, out = c.ROUGH, []
    for e in (1.5e-6, keep, 2e-4):
        c.ROUGH = e
        out.append(f"  roughness {e * 1000:.4f} mm: fall of the main {P1 - outlet(QM, d, LM, P1):.1f} kPa")
    c.ROUGH = keep
    return out


def show(name, lines):
    write_output(__file__, name, wrap(lines))


def wrap(lines):
    out = []
    for s in lines:
        while len(s) > 78:
            i = s.rfind(" ", 0, 78)
            out.append(s[:i])
            s = "    " + s[i + 1:]
        out.append(s)
    return out


def _throat(p):
    from ch25_steam_line import _isentrope
    return _isentrope(p, 1.0, p * nozzle(p, 100)[1])[0]


def dryness(flow, w, d):
    """Hand route: energy balance over the main, kinetic energy left out, P2 of the pipe equation."""
    p2 = outlet(flow, d, LM, P1)
    h = wet(P1, CHI0).h - w * LM * 3.6 / flow
    s = saturated(p=p2)
    return (h - s.hf) / s.hfg


def sheet():
    """Line-sizing sheet of the 800 and 400 kPa zones."""
    rows = [("ST-251 main", "DN20", QM, P1, LM), ("ST-251 main, change", "DN25", QM, P1, LM),
            ("ST-261..265 branch", "DN20", QB, far_end(QM, "DN20", P1)[0], LB),
            ("ST-261..265, change", "DN25", QB, far_end(QM, "DN25", P1)[0], LB),
            ("ST-271..275 after valve", "DN32", QB, PSUP, 3.0), ("ST-281..285 jacket", "DN15", QJ, PSUP, 5.0)]
    o = ["line                      DN      kg/h  P start     u    f       drop kPa   W/m"]
    for name, dn, qq, p, L in rows:
        d = INSIDE[dn] / 1000
        u, _, f = pipe_state(qq, d, p)
        o.append(f"{name:25s} {dn} {qq:7.2f} {p:7.1f} {u:6.2f} {f:.4f} {p - outlet(qq, d, L, p):8.3f} "
                 f"{heat_loss(PIPES[dn][0] / 1000, INS, saturated(p=p).t, ROOM, KI, HO):6.1f}")
    show("h_sheet", o)


def revised_generator(gap):
    """Lowest pressure (kPa) of three generators when the revised cycles start `gap` minutes apart."""
    import sys
    sys.path.append(os.path.join(ROOT, "companion", "revised_steam"))
    import revised_steam as rev
    flow = rev.flow_day(rev.queue(gap, rev.MACHINES), rev.masses(rev.SET_POINT, rev.SUPPLY), rev.MACHINES)
    return min(generator_pressure(flow, 3))


def revised(full, dl):
    """The revised design beside the first one: supply pressure, relief valve, DN25 pipe with the revised cycle."""
    R = lambda key: read("revised_steam", key)
    ps, kabul = R("sterilizer_supply_pressure"), D("atmospheric_pressure_kabul")
    first, heat = R("steam_admission_masses")[0] * 60 / D("pulse_time"), R("steam_admission_masses")[3] * 60 / D("heating_time")
    five = 5 * QJ
    o = [f"supply {ps:.0f} kPa abs = {ps - PATM:.1f} gauge Herat, {ps - kabul:.1f} Kabul; 345 abs = {345 - PATM:.1f}, {345 - kabul:.1f}; chamber at the set point {R('operating_set_pressure'):.1f}",
         f"supply/before valve {ps / 729.7:.3f}: choked as before; valve open at 730 kPa passes {full(729.7):.0f} at 400, {full(729.7, ps):.0f} at {ps:.0f}",
         f"inlet valve {R('inlet_valve_opening'):.1f} mm2 for 81.9: factor {R('inlet_valve_opening') / 81.9:.3f}; DN32 after the valve {flux(first + QJ, .0367) * saturated(p=ps).vg:.1f} m/s"]
    a, b = saturated(p=729.7), saturated(p=ps)
    o.append(f"dryness before the valve that gives 0.97 at {ps:.0f} kPa: {(wet(ps, 0.97).h - a.hf) / a.hfg:.4f}")
    blow = R("jacket_relief_set_pressure") * 1.1
    for town, pa in (("Herat", PATM), ("Kabul", kabul)):
        g = nozzle(blow + pa, pa)[0]
        ar = full(RELIEF) / 3600 / (0.65 * g)
        o.append(f"relief valve {town}: {blow + pa:.1f} kPa abs, G {g:.1f} kg/(m2 s), opening {ar * 1e6:.1f} mm2, diameter {math.sqrt(4 * ar / math.pi) * 1000:.1f} mm")
    o.append(f"revised flow, kg/h: first pulse {first:.2f} + heating {heat:.2f} + five jackets {five:.2f} = {first + heat + five:.1f}; one pulse {first + five:.1f}")
    o.append("DN25/DN25, revised cycle, kPa before the valve: as designed; friction + 20 % and K 10")
    p_two, p_one = revised_generator(14), revised_generator(17)
    for name, q_, p in (("two together", first + heat + five, p_two), ("one pulse", first + five, p_one)):
        x = [before_valve(q_, "DN25", "DN25", p, one=first + QJ, rough_factor=ff, extra_k=kk)[1] for ff, kk in ((1, 0), (1.2, 10))]
        o.append(f"  {name:13s}{p:7.1f} at the generator {x[0]:7.1f} {x[1]:7.1f}; end of the main {end_velocity(q_, 'DN25', p):.1f} m/s")
    x = before_valve(first + heat + five, "DN32", "DN25", p_two, one=first + QJ)[1]
    o.append(f"  DN32 main, two together: {x:.1f} kPa, {end_velocity(first + heat + five, 'DN32', p_two):.1f} m/s")
    for sup in (400, ps):
        p = next(k for k in range(int(sup) + 1, 900) if full(k, sup) >= QB - QJ)
        o.append(f"  open valve passes the first pulse, {QB - QJ:.1f} kg/h, to {sup:.0f} kPa from {p} kPa on")
    o.append(f"leg of 3.8 m in DN25: {3 * E_MOD * 0.0334 * dl / 3.8 ** 2 / 1e6:.0f} MPa")
    for dn in ("DN20", "DN25"):
        do_, wl = PIPES[dn][0] / 1000, 2.1
        m = pipe_mass(dn), WOOL * math.pi / 4 * ((do_ + 2 * INS) ** 2 - do_ ** 2), 1000 * area(INSIDE[dn] / 1000)
        z, w = pipe_inertia(dn) / (do_ / 2), sum(m) * G0
        o.append(f"{dn}: {w:.1f} N/m with insulation and water, {(m[0] + m[2]) * G0:.1f} without insulation; span 2.1 m: "
                 f"stress {w * wl ** 2 / 8 / z / 1e6:.1f} MPa simple, {0.1071 * w * wl ** 2 / z / 1e6:.1f} continuous")
    show("i_revised", o)


def examples():
    o = []
    # example 1: laundry line 300 kg/h, 700 kPa abs, 60 m, DN40, to 500
    d, q0, p = 0.0428, 400.0, 700.0
    u, re, f = pipe_state(q0, d, p)
    p2 = outlet(q0, d, 60, p)
    s = saturated(p=p)
    o += [f"ex1 DN40 400 kg/h 700 kPa 60 m: vg {s.vg:.5f} G {flux(q0, d):.2f} u {u:.2f} Re {re:.4g} f {f:.5f}",
          f"  Darcy {darcy_drop(q0, d, 60, p):.2f} P2 {p2:.1f} u2 {flux(q0, d) * saturated(p=p2).vg:.2f} F {f * 60 / 2 / d:.3f} B {p * s.vg:.2f}"]
    d32 = 0.0367
    o += [f"  DN32: u {pipe_state(q0, d32, p)[0]:.2f} P2 {outlet(q0, d32, 60, p):.1f}"]
    # example 2: Kabul, same gauge pressure at the generator
    pk = P1 - PATM + D("atmospheric_pressure_kabul")
    a2, a3 = far_end(QM, "DN20", pk)
    o += [f"ex2 Kabul gauge {P1 - PATM:.1f} -> absolute {pk:.1f} kPa; end main {a2:.1f}, valve {a3:.1f}, u start {pipe_state(QM, .0225, pk)[0]:.2f}"]
    k400 = 400 - PATM + D("atmospheric_pressure_kabul")
    o += [f"  supply 400 abs = {PSUP - PATM:.2f} gauge; same gauge in Kabul {k400:.2f} abs, {saturated(p=k400).t:.2f} C"]
    # example 3: expansion loop DN40, 24 m, at 700 kPa
    t = s.t
    dl = ALPHA * (t - 20) * 24
    o += [f"ex3 {t:.1f} C, 24 m: {dl * 1000:.1f} mm; leg {math.sqrt(3 * E_MOD * .04826 * dl / 1e8):.2f} m"
          f"; loop of two legs {math.sqrt(3 * E_MOD * .04826 * dl / 2 / 1e8):.2f} m"]
    # exercises
    o += [f"x1 DN25 at 57.06 kg/h, 800: {pipe_state(D_hour(), .0279, P1)[0]:.2f} m/s"]
    x = 0.12
    o += [f"x2 X 0.12 -> {1 - math.sqrt(1 - 2 * x):.4f}"]
    o += [f"x4 leak hole 2 mm at 780 kPa, Cd 0.8: {3600 * .8 * math.pi / 4 * 4e-6 * nozzle(780, 100)[0]:.1f} kg/h; G {nozzle(780, 100)[0]:.0f}"]
    w50, w0 = heat_loss(.0334, .05, s.t, 20, .045, 10), heat_loss(.0334, .02, s.t, 20, .045, 10)
    o += [f"x5 DN25 at {s.t:.1f} C in 20 C: 20 mm {w0:.1f}, 50 mm {w50:.1f} W/m"]
    st = saturated(p=P1)
    o += [f"x6 5 loaded jackets: dryness of 8.2 kg/h {dryness(8.205, heat_loss(.0267, .04, st.t, ROOM, KI, HO), .0225):.3f}"]
    o += [f"x7 largest flow DN20, 20 m, 800: {most(.0225, 20, P1)[0]:.0f}; 40 m {most(.0225, 40, P1)[0]:.0f}; ratio {most(.0225, 20, P1)[0] / most(.0225, 40, P1)[0]:.3f}"]
    a = after_valve(730, .97, 330)
    o += [f"x8 730 -> 330 kPa, 0.97: {a.chi:.4f}; u in DN32 {flux(QB, .0367) * saturated(p=330).vg:.1f} m/s"]
    o += [f"x9 carbon steel: {constant('thermal_expansion_carbon_steel') * (st.t - ROOM) * 26 * 1000:.1f} mm against {ALPHA * (st.t - ROOM) * 26 * 1000:.1f}"]
    o += [f"x6 with five jackets fed: {(8.205 + heat_loss(.0267, .04, st.t, ROOM, KI, HO) * 40 * 3.6 / st.hfg) / CHI0:.2f} kg/h enter"]
    show("z_examples", o)


def D_hour():
    return max(D("steam_hourly_profile"))


if __name__ == "__main__":
    main()
