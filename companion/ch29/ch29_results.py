"""Chapter 29: every printed number and the plot data.   python companion/ch29/ch29_results.py"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import ch29_logic as L  # noqa: E402
import ch29_parts as P  # noqa: E402
from bookdata import publish, read, write_output  # noqa: E402
from ch29_skid import (D, G, density, design_point, drain_opened, fresh_tds, head, shaft_kw, silica_solubility, skid,  # noqa: E402
                       speed_for, table, tcf, train, valve_flow, valve_kv,
                       wall_silica, winter_setting)

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")


def out(name, lines):
    write_output(__file__, name, [w for s in lines for w in textwrap.wrap(s, 76, subsequent_indent="    ")])


TW, TS = D("raw_water_temperature_winter"), D("raw_water_temperature_summer")
PS, VP = D("pump_suction_pressure"), D("first_pass_permeate_flow")
VD, VR = D("first_pass_concentrate_flow"), D("first_pass_recycle_flow")
SI, POL = D("raw_silica"), D("design_polarisation_factor")


def csv(name, header, rows):
    path = os.path.join(DATA, name)
    text = header + "\n" + "\n".join(",".join(f"{x:.6g}" for x in r) for r in rows) + "\n"
    if os.path.exists(path) and open(path, encoding="utf-8").read() == text:
        return                                            # unchanged data must not make a figure look old
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def wall(y):
    """With the design factor 1.10, which belongs to an element recovery near 0.14."""
    return POL * SI / (1 - y)


def duty():
    lines, v = [], VP + VD + VR
    eta = D("high_pressure_pump_efficiency")
    lines.append(f"pump flow {VP} + {VD:.4f} + {VR:.4f} = {v:.4f} m3/h (design {D('first_pass_pump_flow')})")
    for name, t, pf, q, vp in (("Herat winter", TW, D("first_pass_feed_pressure_winter"), v, VP),
                               ("Herat summer", TS, D("first_pass_feed_pressure_summer"), v, VP),
                               ("Kabul winter", D("raw_water_temperature_winter_kabul"),
                                D("first_pass_feed_pressure_winter_kabul"), D("first_pass_pump_flow_kabul"), VP)):
        dp = pf - PS
        w = q / 3600 * dp * 1000 / eta
        lines += [f"{name}: rise {dp:.4f} MPa, density {density(t):.1f}, head {dp * 1e6 / density(t) / G:.1f} m",
                  f"  hydraulic {q / 3600 * dp * 1000:.4f} kW, electric at eta {eta}: {w:.4f} kW, {w / vp:.4f} kWh/m3"]
    lines.append(f"design file: {D('first_pass_pump_power')} kW, {D('first_pass_specific_energy')} kWh/m3;"
                 f" Kabul {D('first_pass_pump_power_kabul')}, {D('first_pass_specific_energy_kabul')}")
    s = speed_for(v, D("first_pass_feed_pressure_winter") - PS, TW)
    e = table("efficiency_pct", v / s) / 100
    sh = shaft_kw(v, s, TW)
    lines += [f"read pump, speed {s:.4f}: efficiency {e:.3f}, shaft {sh:.4f} kW",
              f"  motor 0.88 and drive 0.95 (assumed): total {e * .88 * .95:.3f}, electric {sh / .88 / .95:.3f} kW,"
              f" {sh / .88 / .95 / VP:.3f} kWh/m3",
              f"head at full speed, 17 stages {head(v, 1, 'head_17_m'):.1f} m, 19 stages {head(v):.1f} m;"
              f" at 2.0: {head(2.0, 1, 'head_17_m'):.1f}, {head(2.0):.1f}"]
    k = speed_for(2.0, D("first_pass_feed_pressure_winter_kabul") - PS, 8.0)
    lines.append(f"Kabul speed {k:.3f}; margin of head at full speed"
                 f" {head(2.0) / ((D('first_pass_feed_pressure_winter_kabul') - PS) * 1e6 / density(8.0) / G) - 1:.3f}")
    out("a_duty", lines)


def point(setting, mw):
    lines = [f"permeability slope A Aw TCF ageing = m3/h per MPa: winter "
             f"{slope(TW):.4f}, summer {slope(TS):.4f}; TCF {tcf(TW):.4f}, {tcf(TS):.4f}",
             f"valves set in winter: Kv outlet {setting['kv_out']:.4f}, drain {setting['kv_drain']:.4f},"
             f" recycle {setting['kv_recycle']:.4f}",
             f"  drop of the outlet valve {(1.9 / setting['kv_out']) ** 2 * .1:.4f} MPa,"
             f" concentrate pressure {mw['pc']:.4f} MPa"]
    pim = D("softened_osmotic_pressure") / D("softened_tds")
    lines.append(f"osmotic pressure per mg/L {pim:.4e} MPa")
    res = {}
    for t, new in ((TW, 0), (18.0, 0), (TS, 0), (TW, 1), (TS, 1)):
        r = skid(t, 1.0, **setting, new=bool(new))
        res[t, new] = r
        lines += [f"t {t}, {'new' if new else 'aged'}: feed {r['pf']:.4f} MPa, pump {r['pump']:.3f}, permeate {r['permeate']:.3f},",
                  f"  drain {r['drain']:.4f}, recycle {r['recycle']:.4f}, recovery {r['recovery']:.4f},"
                    f" permeate {r['tds']:.1f} mg/L",
                  f"  highest element recovery {max(e['recovery'] for e in r['rows']):.3f}, drop {r['drop']:.4f} MPa",
                  f"  first flux {r['rows'][0]['flux']:.1f}, mean {r['permeate'] / 64.8 * 1000:.1f}, last housing"
                  f" {r['last']:.3f}, shaft {r['shaft']:.3f} kW",
                  f"  last element recovery {r['rows'][-1]['recovery']:.3f}, factor {math.exp(.7 * r['rows'][-1]['recovery']):.3f}:"
                  f" silica at the wall {wall_silica(r, r['recovery']):.1f}, solubility {silica_solubility(t):.1f} mg/L;"
                  f" shaft per m3 {r['shaft'] / r['permeate']:.3f} kWh"]
    r = res[TS, 0]
    mean_p = (r["pf"] + r["pc"]) / 2
    lines.append(f"summer over winter permeate {r['permeate'] / VP:.3f}; mean pressure {mean_p:.3f} MPa")
    m = design_point(TW)
    for name, t, k in (("design winter", TW, m), ("July, untouched", TS, r)):
        pm = (k["pf"] + k["pc"]) / 2
        lines.append(f"{name}: area mean of the osmotic difference from the march {k['dpi']:.4f} MPa; by hand"
                     f" {slope(t):.3f} x ({pm:.3f} - 0.05 - {k['dpi']:.4f}) = {slope(t) * (pm - .05 - k['dpi']):.3f} m3/h")
    lines.append(f"pump head at {r['pump']:.3f} m3/h: {head(r['pump']):.1f} m = {density(TS) * G * head(r['pump']) / 1e6:.3f} MPa;"
                 f" drop of the outlet valve {(r['pump'] / setting['kv_out']) ** 2 * .1:.3f} MPa")
    kv, o = drain_opened(TS, .70, setting)
    lines += [f"July, full speed, drain opened to recovery 0.70: Kv {kv:.3f}, permeate {o['permeate']:.3f}, drain {o['drain']:.3f},"
              f" last housing {o['last']:.3f}, silica at the wall {wall_silica(o, .7):.1f},",
              f"  shaft {o['shaft']:.3f} kW, {o['shaft'] / o['permeate']:.3f} kWh/m3, first flux {o['rows'][0]['flux']:.1f};"
              f" slow pump first flux {design_point(TS)['rows'][0]['flux']:.1f}"]
    # curves: pump with outlet valve, and the membranes with their two valves
    rows = []
    for k in range(27):
        v = .6 + k * .1
        rise = density(TW) * G * head(v) / 1e6
        rows.append((v, PS + rise, PS + rise - (v / setting["kv_out"]) ** 2 * .1))
    csv("ch29-pump.csv", "v,p,pv", rows)
    for tag, t in (("winter", TW), ("summer", TS)):
        rows = []
        for k in range(14):
            sp = .55 + k * .035
            r = skid(t, sp, **setting)
            rows.append((r["pump"], r["pf"], r["permeate"], r["recovery"]))
        csv(f"ch29-system-{tag}.csv", "v,p,vp,y", rows)
    for s, tag in ((speed_for(1.9, D("first_pass_feed_pressure_summer") - PS, TS), "slow"),):
        csv(f"ch29-pump-{tag}.csv", "v,p", [(.6 + k * .1, PS + density(TS) * G * head(.6 + k * .1, s) / 1e6)
                                           for k in range(24)])
    out("b_point", lines)
    return res


def slope(t, age=None):
    return (D("first_pass_elements") * D("membrane_element_area") * D("membrane_water_permeability") * tcf(t)
            * (D("membrane_water_ageing") if age is None else age) / 1000)


def knobs(setting, res):
    lines = []
    sw = speed_for(1.9, D("first_pass_feed_pressure_winter") - PS, TW)
    ss = speed_for(1.9, D("first_pass_feed_pressure_summer") - PS, TS)
    pcs = design_point(TS)["pc"]
    fixed = res[TS, 0]
    full = shaft_kw(1.9, 1.0, TS)
    slow = shaft_kw(1.9, ss, TS)
    lines += [f"speed ratio winter {sw:.4f} ({sw * 2900:.0f} rpm), summer {ss:.4f} ({ss * 2900:.0f} rpm)",
              f"summer, untouched: {fixed['permeate']:.3f} m3/h, shaft {fixed['shaft']:.3f} kW,"
              f" {fixed['shaft'] / fixed['permeate']:.3f} kWh/m3",
              f"summer, outlet valve: shaft {full:.3f} kW, {full / VP:.3f} kWh/m3; valve drop"
              f" {PS + density(TS) * G * head(1.9) / 1e6 - D('first_pass_feed_pressure_summer'):.3f} MPa",
              f"summer, slower pump: shaft {slow:.3f} kW, {slow / VP:.3f} kWh/m3, saving {1 - slow / full:.3f}",
              f"electric, motor 0.88, drive 0.95 only with the slow pump: untouched {fixed['shaft'] / fixed['permeate'] / .88:.3f},"
              f" outlet valve {full / VP / .88:.3f}, slower pump {slow / VP / .88 / .95:.3f} kWh/m3,"
              f" saving {1 - slow / full / .95:.3f}",
              f"winter, slower pump {shaft_kw(1.9, sw, TW):.3f} kW, valve {shaft_kw(1.9, 1, TW):.3f} kW",
              f"summer: needed rise {D('first_pass_feed_pressure_summer') - PS:.4f} MPa;"
              f" static share: {PS:.1f}"]
    # only the speed is controlled, the two concentrate valves stay as in winter
    d = valve_flow(setting["kv_drain"], pcs)
    r = valve_flow(setting["kv_recycle"], pcs - PS)
    lines += [f"summer concentrate pressure {pcs:.4f} MPa; winter valves give drain {d:.4f}, recycle {r:.4f},",
              f"  recovery {VP / (VP + d):.4f}, last housing {d + r:.3f} m3/h, wall silica"
              f" {wall_silica(design_point(TS, drain=d, recycle=r), VP / (VP + d)):.1f}"
              f" of {silica_solubility(TS):.1f}",
              f"summer valves: drain Kv {valve_kv(VD, pcs):.4f}, recycle Kv {valve_kv(VR, pcs - PS):.4f}"]
    pcw = design_point(TW)["pc"]
    dw = valve_flow(valve_kv(VD, pcs), pcw)
    rw = valve_flow(valve_kv(VR, pcs - PS), pcw - PS)
    lines += [f"summer valves in winter: drain {dw:.4f}, recovery {VP / (VP + dw):.4f}, recycle {rw:.4f}",
              f"recovery allowed by silica: winter {1 - POL * SI / silica_solubility(TW):.3f},"
              f" summer {1 - POL * SI / silica_solubility(TS):.3f}"]
    # gains round the winter point, the outlet valve wide open
    base = dict(kv_out=1e6, kv_drain=setting["kv_drain"], kv_recycle=setting["kv_recycle"])
    a = skid(TW, sw, **base)
    b = skid(TW, sw * 1.01, **base)
    e = skid(TW, sw, **dict(base, kv_drain=base["kv_drain"] * 1.01))
    g11, g12 = (b["permeate"] / a["permeate"] - 1) * 100, (e["permeate"] / a["permeate"] - 1) * 100
    g21, g22 = (b["drain"] / a["drain"] - 1) * 100, (e["drain"] / a["drain"] - 1) * 100
    rel = 1 / (1 - g12 * g21 / g11 / g22)
    lines += [f"gains (percent per percent): permeate/speed {g11:.3f}, permeate/valve {g12:.3f},",
              f"  drain/speed {g21:.3f}, drain/valve {g22:.3f}; relative gain {rel:.4f}"]
    out("c_knobs", lines)
    return sw, ss


def valves(setting):
    pcw = design_point(TW)["pc"] * 1000
    atm = D("atmospheric_pressure")
    p1 = pcw + atm
    lim = P.valve_limit(p1, TW)
    mid = P.highest_middle_pressure(atm, TW)
    m0 = design_point(TW, recycle=0.0)
    m1 = design_point(TW)
    a, b = P.valve_limit(p1, TW), P.valve_limit(mid, TW)
    lines = [f"drain valve: Kv {VD:.4f}/sqrt({pcw / 100:.3f}) = {setting['kv_drain']:.4f}",
             f"recycle: drop {pcw / 1000 - PS:.4f} MPa, Kv {setting['kv_recycle']:.4f}",
             f"without recycle: last housing {m0['rows'][-1]['flow']:.3f}, feed salt {m0['feed_tds']:.0f},"
             f" pressure {m0['pf']:.4f}, permeate {m0['tds']:.2f} mg/L",
             f"with recycle: {m1['rows'][-1]['flow']:.3f}, {m1['feed_tds']:.0f}, {m1['pf']:.4f}, {m1['tds']:.2f}",
             f"fresh salt {fresh_tds():.1f}; concentrate salt {m1['conc_tds']:.0f} and {m0['conc_tds']:.0f} mg/L",
             f"pump power ratio with/without {m1['pump'] * (m1['pf'] - PS) / (m0['pump'] * (m0['pf'] - PS)):.3f}",
             f"boiling in the valve: inlet {p1:.0f} kPa abs, drop {pcw:.0f}, limit {lim:.0f} kPa (FL 0.90)",
             f"  flow lost against the Kv formula {1 - math.sqrt(lim / pcw):.3f}",
             f"  middle pressure at most {mid:.0f} kPa abs = {mid - atm:.0f} gauge; first drop {p1 - mid:.0f} of {a:.0f},"
             f" second {mid - atm:.0f} of {b:.0f}",
             f"nominal jet diameter for Cd 0.6: {math.sqrt(P.leak_area(VD, pcw / 1000, TW) * 4 / math.pi):.2f} mm"]
    made1 = sum(e["flux"] for e in m1["rows"][:3]) * 2 * D("membrane_element_area") / 1000
    r2 = 2 * 0.70 + made1 - VP - VD
    m2 = design_point(TW, recycle=r2)
    lines += [f"end of stage 1: ({m1['pump']:.3f} - {made1:.3f})/2 = {(m1['pump'] - made1) / 2:.3f} m3/h per housing",
              f"for 0.70 there: recycle {r2:.3f}, pump {m2['pump']:.3f}, pressure {m2['pf']:.4f}, feed salt"
              f" {m2['feed_tds']:.0f}, permeate {m2['tds']:.2f} mg/L, end of stage 1 {m2['rows'][2]['flow']:.3f},"
              f" hydraulic power x {m2['pump'] * (m2['pf'] - PS) / (m1['pump'] * (m1['pf'] - PS)):.3f},"
              f" head {(m2['pf'] - PS) * 1e6 / density(TW) / G:.1f} m, pump gives {head(m2['pump']):.1f} m"]
    pcs = design_point(TS, recycle=r2)["pc"]
    lines.append(f"that recycle in summer: concentrate {pcs:.3f} MPa, Kv {valve_kv(r2, pcs - PS):.3f}; in winter"
                 f" {valve_kv(r2, m2['pc'] - PS):.3f}")
    pa = D("atmospheric_pressure")
    for name, d in (("winter", design_point(TW)), ("summer", design_point(TS))):
        kv, steps = P.drain_line(VD, d["pc"] * 1000 + pa, pa, .22, .55, t=TW if name == "winter" else TS)
        lines += [f"orifice 0.22, valve, orifice 0.55, {name}: valve kv {kv:.3f}; inlet, drop, largest useful drop:"]
        lines += ["  " + ", ".join(f"{x:.0f}" for x in s) + " kPa" for s in steps]
    lines += [f"one orifice for the middle pressure above: kv {VD / math.sqrt(7.50):.3f}, but summer needs"
              f" {VD / math.sqrt(design_point(TS)['pc'] / .1):.3f} in all",
              f"flushing 1.9 m3/h at 0.30 MPa needs kv {1.9 / math.sqrt(3):.2f}; the drain valve passes"
              f" {.153 * math.sqrt(3):.2f}"]
    out("d_valves", lines)


def suction():
    lines = []
    for ps in (.2, .1, .05, 0.0, -.05):
        lines.append(f"suction {ps:+.2f} MPa gauge: NPSH available {P.npsh_available(ps, TS):.1f} m (26 C)")
    for v in (1.9, 2.6, 4.0):
        lines.append(f"flow {v}: required {table('npshr_m', v):.2f} m, lowest suction {P.lowest_suction(v, TS) * 1000:.0f} kPa gauge,"
                     f" Kabul {P.lowest_suction(v, 22., p_atm=D('atmospheric_pressure_kabul')) * 1000:.0f} (NPSH available = 1.25 x required);"
                     f" with factor 1: {P.lowest_suction(v, TS, 1.) * 1000:.0f} and"
                     f" {P.lowest_suction(v, 22., 1., D('atmospheric_pressure_kabul')) * 1000:.0f}")
    r = P.closed_pump_heating(.003)
    lines += [f"pump closed: shaft {19 * table('shaft_kw_per_stage', 0):.3f} kW in 3 L: {r:.4f} K/s, {r * 60:.2f} K/min,"
              f" 26 to 45 C in {19 / r / 60:.1f} min",
              f"at 1.9 m3/h in winter the water warms by {P.pump_warming(1.9, .9468, TW):.2f} K in the pump",
              f"outlet or drain closed at the start: 45 s ramp + 10 s delay: {55 * r:.1f} K"]
    out("e_suction", lines)


def housing():
    m = design_point(TW)
    shut = PS + density(TW) * G * head(0) / 1e6
    r = m["rows"]
    d1, d2 = m["pf"] - r[2]["pressure"], r[2]["pressure"] - r[5]["pressure"]
    p300 = 300 * 6.894757e-3
    lines = [f"end force: {P.end_force(m['pf']) / 1000:.2f} kN at {m['pf']:.3f} MPa,"
             f" {P.end_force(p300) / 1000:.2f} kN at 300 psi = {p300:.3f} MPa; area {math.pi / 4 * .1016 ** 2 * 1e4:.2f} cm2",
             f"highest possible pressure (closed valves) {shut:.3f} MPa: {P.end_force(shut) / 1000:.2f} kN",
             f"drop stage 1 {d1 * 1000:.1f} kPa, stage 2 {d2 * 1000:.1f} kPa; push on the stack"
             f" {P.end_force(d1):.0f} and {P.end_force(d2):.0f} N",
             f"limits 0.1 MPa per element and 0.35 MPa per housing, three elements 0.30: {P.end_force(.30):.0f} N",
             f"shut-off head {head(0):.1f} m = {shut - PS:.3f} MPa; with suction 0.30: {shut + .1:.2f} MPa",
             f"entrance flow stage 1 {1.9 / 2:.3f}, stage 2 {r[2]['flow'] * 2 - 0:.3f} m3/h per housing",
             "stored energy in 27 L at 1.18 MPa: water {:.0f} J, air {:.0f} kJ, bulk modulus {:.2f} GPa".format(
                 *(lambda e: (e[0], e[1] / 1000, e[2] / 1e9))(P.stored_energy(.0267, m["pf"]))),
             f"fibre angle {math.degrees(math.atan(math.sqrt(2))):.1f} degrees"]
    out("f_housing", lines)


def seals():
    m = design_point(TW)
    s = design_point(TS)
    dp = m["pc"] - .05
    lines = [f"tail end: difference {dp:.3f} MPa, concentrate {m['conc_tds']:.0f} mg/L, jet speed"
             f" {math.sqrt(2 * dp * 1e6 / density(TW)):.1f} m/s"]
    for a in (.05, .1, .5, 1.0):
        q = P.leak_flow(a, dp, TW)
        c = m["tds"] + q / VP * (m["conc_tds"] - m["tds"])            # the pump speed holds the sum at 1.2
        lines.append(f"gap {a:4.2f} mm2: {q:.4f} m3/h ({q / VP * 100:.2f} %), permeate {c:.1f} mg/L,"
                     f" {P.conductivity(c):.0f} uS/cm")
    q = P.leak_flow(.5, m["pf"] - .05, TW)
    lines.append(f"0.5 mm2 at the feed end: {m['tds'] + q / VP * (m['feed_tds'] - m['tds']):.1f} mg/L")
    lim = 1.5 * s["tds"]
    ql = (lim - m["tds"]) * VP / (m["conc_tds"] - m["tds"])
    a = P.leak_area(ql, dp, TW)
    lines += [f"summer {s['tds']:.1f} mg/L = {P.conductivity(s['tds']):.1f} uS/cm; winter {m['tds']:.1f} ="
              f" {P.conductivity(m['tds']):.1f}",
              f"alarm at 1.5 x summer: {lim:.1f} mg/L = {P.conductivity(lim):.0f} uS/cm; hidden leak in winter"
              f" {ql:.4f} m3/h, {a:.3f} mm2, round hole {math.sqrt(4 * a / math.pi):.2f} mm",
              f"salt passage winter {m['tds'] / mean_feed(m):.4f}, summer {s['tds'] / mean_feed(s):.4f}"]
    lw = 1.5 * m["tds"]
    qw = (lw - m["tds"]) * VP / (m["conc_tds"] - m["tds"])
    lines.append(f"alarm at 1.5 x the winter value: {P.conductivity(lw):.0f} uS/cm finds {P.leak_area(qw, dp, TW):.3f} mm2")
    # permeate tube of the last housing, from the feed end to the outlet
    rows, vol, salt = [], 0.0, 0.0
    ql = P.leak_flow(.1, dp, TW)
    for k, e in enumerate(m["rows"][3:]):
        for part in range(10):
            dv = e["flux"] * 7.2 / 1000 / 10
            vol += dv
            salt += dv * e["tds"]
            extra = ql if k >= 2 else 0.0
            cl = P.mix(vol, salt / vol, extra, e_prev) if k >= 2 else salt / vol
            rows.append((k + (part + 1) / 10, P.conductivity(salt / vol), P.conductivity(cl)))
        e_prev = m["rows"][3 + k]["wall"] / math.exp(.7 * e["recovery"])
        lines.append(f"last housing, element {k + 1}: flux {e['flux']:.1f}, permeate {e['tds']:.1f} mg/L,"
                     f" mixed so far {P.conductivity(salt / vol):.1f} uS/cm")
    csv("ch29-probe.csv", "x,good,leak", rows)
    j = [r for r in rows if abs(r[0] - 2.1) < .01][0]
    k_ = [r for r in rows if abs(r[0] - 2.0) < .01][0]
    lines.append(f"gap 0.1 mm2 at the second connector: {k_[2]:.1f} -> {j[2]:.1f} uS/cm; at the outlet {rows[-1][2]:.1f}"
                 f" instead of {rows[-1][1]:.1f}")
    whole = P.mix(VP, m["tds"], ql, 2100)
    lines.append(f"  whole permeate then {P.conductivity(whole):.1f} uS/cm")
    out("g_seals", lines)
    return lim


def mean_feed(m):
    return m["feed_tds"] * math.log(m["conc_tds"] / m["feed_tds"]) / (1 - m["feed_tds"] / m["conc_tds"])


def stopping():
    ch, vh = P.hold_up()
    m = design_point(TW)
    pim = D("softened_osmotic_pressure") / D("softened_tds")
    dpi = m["conc_tds"] * pim
    j = slope(TW) * dpi
    lines = [f"0.03 MPa stands for {P.static_height(.03):.2f} m of water; 0.05 MPa for {P.static_height(.05):.2f} m",
             f"feed-side water: {ch * 1000:.1f} L in the channels, {vh * 1000:.1f} L with ends and pipes",
             f"osmotic difference at the last element {dpi:.3f} MPa: flow back if all were so {j * 1000:.0f} L/h",
             f"  mean concentrate (stream, no layer at the wall) {mean_feed(m):.0f} mg/L: {mean_feed(m) * pim:.3f} MPa, {slope(TW) * mean_feed(m) * pim * 1000:.0f} L/h,"
             f" {slope(TW) * mean_feed(m) * pim * 1000 / 60:.1f} L/min"]
    for cw, ce, name in ((16.0, 100.0, "permeate"), (D("softened_tds"), 900.0, "softened water")):
        v = P.flush_volume(m["conc_tds"], cw, ce)
        lines.append(f"flush with {name} to {ce:.0f} mg/L: {v * 1000:.0f} L, {v / 1.9 * 60:.1f} min at 1.9 m3/h")
    lines += [f"silica left standing {SI / .3:.1f} mg/L, solubility {silica_solubility(TW):.1f}",
              f"one flush a day of the {D('permeate_design_day') * D('permeate_loss_fraction') * 1000:.0f} L/d allowed for losses"]
    out("h_stop", lines)
    return P.flush_volume(m["conc_tds"], 16.0, 100.0)


def instruments():
    lines = []
    for k, v in P.recovery_errors(.7, .02).items():
        lines.append(f"recovery from {k}: 0.700 +- {v:.4f} (standard), +- {2 * v:.3f} (two)")
    drop = D("first_pass_pressure_drop") * 1000
    span = 1600.0
    g = .01 * span
    lines += [f"drop {drop:.1f} kPa; 15 percent of it {.15 * drop:.1f} kPa",
              f"two gauges 0 to 1600 kPa, class 1 percent: +-{g:.0f} each, difference {g * math.sqrt(2):.1f} kPa",
              f"one difference transmitter 0 to 100 kPa, 0.5 percent: {.5:.1f} kPa",
              f"limit silica winter {1 - POL * SI / silica_solubility(TW):.3f} against 0.700: room"
              f" {1 - POL * SI / silica_solubility(TW) - .7:.3f}"]
    m = train(1.9, D("first_pass_feed_tds"), 1.1837, TW)
    salt_in = 1.9 * D("first_pass_feed_tds")
    salt_out = 1.2 * m["tds"] + .7 * m["conc_tds"]
    lines.append(f"salt balance: in {salt_in:.1f}, out {salt_out:.1f} g/h")
    c = P.conductivity
    lines.append(f"drift: 1.24 uS/cm per mg/L for the well water, {c(1):.2f} for dilute NaCl")
    out("i_instruments", lines)


def logic():
    n, bad = L.examine(L.next_state)
    m, worse = L.examine(L.forgetful)
    cl = dict(clean_key=True, spool_in=True)
    lines = [f"states {len(L.STATES)} x memory 2 x inputs 2^{len(L.INPUTS)}: {n} cases, {len(bad)} broken rules",
             "trip, demand ends and returns, then reset: "
             + " > ".join(L.follow([*L.START, dict(run=True, suction_ok=False), {}, L.RUN, dict(L.RUN, reset=True)])[0]),
             "cleaning: " + " > ".join(L.follow([cl, {}, dict(time_done=True), *L.START, dict(L.DONE, released=True)])[0]),
             "seeded faults found: " + ", ".join(f"rule {k}: {sum(r[0] == str(k) for _, r in L.examine(p)[1])}"
                                                 for k, p in L.SEEDED.items()),
             f"quality forgotten: {len(worse)} broken rules in {m}, states {sorted({s for s, _ in worse})}",
             "normal day: " + " > ".join(L.normal_day()[0]),
             f"  broken rules seen with the forgetful program: {len(L.normal_day(L.forgetful)[1])}",
             f"ramp: from 0.20 to 1.18 MPa in 45 s: {.98 / 45:.4f} MPa/s; fastest allowed 0.07: {.98 / .07:.0f} s"]
    out("j_logic", lines)


def cleaning():
    c = P.cleaning()
    lines = [f"empty housing {c['housing'] * 1000:.1f} L, three {3 * c['housing'] * 1000:.0f} L, pipes {c['pipes'] * 1000:.0f} L,"
             f" total {c['total'] * 1000:.0f} L",
             f"stage 1: 2 x 2.0 = 4.0 m3/h, velocity in 40 mm {c['velocity']:.2f} m/s; stage 2: 2.0 m3/h",
             f"heater for 150 L, 15 to 35 C in one hour {c['heater']:.2f} kW",
             "both stages in series at 4.0: last housing 4.0 m3/h against the limit 3.6",
             f"sharing: concentrate of the RO left in the housings {P.hold_up()[1] * 1000:.0f} L"]
    out("k_cleaning", lines)


def exercises():
    lines = []
    # E: second place, small workshop unit used in the examples
    q, dp = 3.2, .95
    lines.append(f"example 1: {q / 3600 * dp * 1000:.4f} kW hydraulic, /0.45 = {q / 3600 * dp * 1000 / .45:.3f} kW, /2.4 ="
                 f" {q / 3600 * dp * 1000 / .45 / 2.4:.3f} kWh/m3; head {dp * 1e6 / 998 / G:.1f} m; Kv drain"
                 f" {.8 / math.sqrt(11.0):.4f}")
    r18 = tcf(18) / tcf(10)
    lines.append(f"example 2: TCF ratio 18/10 {r18:.4f}")
    set_new = winter_new()
    r = skid(TS, 1.0, **set_new, new=True)
    lines.append(f"set in winter with new membranes: kv out {set_new['kv_out']:.3f}, drain {set_new['kv_drain']:.4f};"
                 f" summer permeate {r['permeate']:.3f}, recovery {r['recovery']:.4f}, wall {wall(r['recovery']):.1f}")
    k40 = D("first_pass_recovery_limit_kabul")
    for vd in (.35, .47, .49):
        lines.append(f"drain {vd}: recovery {VP / (VP + vd):.3f}, silica at the wall in winter"
                     f" {wall_silica(design_point(TW, drain=vd), VP / (VP + vd)):.1f} of {silica_solubility(TW):.1f}")
    y40 = D("first_pass_recovery_limit")
    lines.append(f"drain at the winter limit {y40}: {VP * (1 / y40 - 1):.3f} m3/h; Kabul {k40}: {VP * (1 / k40 - 1):.3f}")
    v = P.leak_flow(.2, .7, 20)
    lines.append(f"exercise leak: 0.2 mm2 at 0.70 MPa: {v:.4f} m3/h; into 0.80 m3/h of 12 mg/L from 1500:"
                 f" {P.mix(.8, 12, v, 1500):.1f}")
    e = P.recovery_errors(.85, .02)
    lines.append(f"recovery 0.85: {e}")
    for t in (15.,):
        lines.append(f"recovery allowed at {t}: solubility {silica_solubility(t):.1f}, {1 - POL * SI / silica_solubility(t):.3f};"
                     f" summer at 0.79 waste {VP * (1 / .79 - 1):.3f} against {VD:.3f}")
    lines.append(f"0.75 in summer: drain {VP / 3:.3f} m3/h, saved {(VD - VP / 3) * 17.188:.2f} m3/d; wall {wall(.75):.1f}")
    lines.append(f"booster lost, 0.05: {P.npsh_available(.05, TS):.1f} m; 1.25 x 1.15 = {1.25 * 1.155:.2f} m")
    d18, d75 = design_point(18.0), design_point(TS, drain=.40, recycle=.30)
    rise = (d18["pf"] - PS) * 1e6 / density(18.0) / G
    sp = speed_for(d18["pump"], d18["pf"] - PS, 18.0)
    lines += [f"18 C, 1.2 m3/h: feed pressure {d18['pf']:.4f}, concentrate {d18['pc']:.4f}, head {rise:.1f} m, speed {sp:.4f},"
              f" {sp * 2900:.0f} rpm, head read at {1.9 / sp:.2f} m3/h: {head(1.9 / sp):.1f} m",
              f"0.75 in summer with recycle 0.30: pressure {d75['pf']:.4f}, permeate {d75['tds']:.1f} mg/L, last {d75['rows'][-1]['flow']:.3f}"]
    lines += [f"spring by hand: net {1.019 / 1.34:.3f}, mean {1.019 / 1.34 + .139:.3f}, feed {1.019 / 1.34 + .139 + .026:.3f}, density {density(18.0):.1f}",
              "full speed heads: " + ", ".join(f"{x}: {head(x):.1f}" for x in (2.2, 2.3, 2.4, 1.9 / .83)) + f"; x 0.83^2 = {.83 ** 2 * head(1.9 / .83):.1f} m",
              f"per m3 of pump water {1.877 / 3.2:.3f}"]
    # exercises 1, 2, 6, 7, 8, 9 and self tests
    w1 = 2.8 / 3600 * .90e6
    a8 = math.pi * .203 ** 2 / 4
    pk, r22 = 81.58, density(22.0)
    lines += [f"exercise 1: {w1:.0f} W, {w1 / .48:.0f} W, {w1 / .48 / 2100:.3f} kWh/m3; exercise 2: kv {.30 / math.sqrt(9):.2f}",
              f"exercise 6: area {a8:.5f} m2, {a8 * 1500:.1f} kN; exercise 7: {G * 4:.0f} kPa",
              f"exercise 8: {50 * math.log(1980 / 40):.0f} L; exercise 9: P_sat {P.if97.p_sat(22.0):.2f} kPa, density {r22:.1f}, {(pk - P.if97.p_sat(22.0)) * 1000 / r22 / G:.2f} m",
              f"Kabul air against Herat: {(90.75 - pk) * 1000 / density(TS) / G:.2f} m",
              f"cases with one more input {2 * 8 * 2 * 2 ** len(L.INPUTS)}"]
    # gain of the pump speed in small steps of thought
    s0 = speed_for(1.9, D("first_pass_feed_pressure_winter") - PS, TW)
    m = (head(1.9 / s0 + .05) - head(1.9 / s0 - .05)) / .1 * s0 * density(TW) * G / 1e6
    dp0 = D("first_pass_feed_pressure_winter") - PS
    first = 2 * dp0 - m * 1.9
    lines += [f"speed gain: slope m {m:.3f}, first term {first:.2f}, second {m * 2.7:.2f}, sum {first + m * 2.7:.2f}, / 1.019 = {(first + m * 2.7) / 1.019:.2f}"]
    out("m_examples", lines)


def revised():
    """The revised design beside the first one: array 1:1:1, 23 stages, limits of the first winter (Herat unless named)."""
    w = lambda key: read("revised_water", key)                                                  # noqa: E731
    rho_g = lambda t: density(t) * G / 1e6                                                      # noqa: E731
    line, more = design_point(TW, array=(1, 1, 1)), design_point(TW, recycle=.504)
    hyd = lambda m: m["pump"] / 3600 * (m["pf"] - PS) * 1000                                    # noqa: E731
    warm, up = design_point(TS, array=(1, 1, 1)), w("high_pressure_pump_stages") / 19
    lines = [f"1:1:1 winter: feed {line['pf']:.4f} MPa, drop {line['drop'] * 1000:.1f} kPa, least concentrate"
             f" {min(r['flow'] for r in line['rows']):.3f} m3/h, highest element recovery {max(r['recovery'] for r in line['rows']):.3f}",
             f"  hydraulic power / that of 2:1 with recycle 0.504: {hyd(line) / hyd(more):.3f}",
             f"  Kv of the recycle valve winter {valve_kv(VR, line['pc'] - PS):.4f}, summer {valve_kv(VR, warm['pc'] - PS):.4f}"]
    for site, t, v, vw in (("", TW, 1.9, None), ("_kabul", D("raw_water_temperature_winter_kabul"), 2.0, 1.2 / .55)):
        need = (w("first_pass_feed_pressure_winter" + site) - PS) / rho_g(t)
        lines.append(f"{site or 'herat'}: needed {need:.1f} m; 19 stages {head(v):.1f} m ({head(v) / need - 1:+.3f}), 23 stages by"
                     f" 23/19: {head(v) * up:.1f} m ({head(v) * up / need - 1:+.3f}), speed {speed_for(v, need * rho_g(t) / up, t):.3f}")
        if vw:
            old = (w("first_pass_feed_pressure_first_winter_fouled" + site) - PS) / rho_g(t)
            lines.append(f"  recovery 0.55, permeability 0.72 of new: needed {old:.1f} m at {vw:.2f} m3/h, 23 stages {head(vw) * up:.1f} m")
    shut = rho_g(TW) * head(0) * up
    lines.append(f"closed valve, 23 stages: rise {shut:.3f} MPa; with suction 0.20, 0.30, 0.39: "
                 + ", ".join(f"{shut + p:.3f}" for p in (.20, .30, .39)))
    beta, sat, limit = w("silica_polarisation_factor"), silica_solubility(TW), w("silica_recovery_limit")
    off = 1 - beta * SI / sat
    lines += [f"film factor {beta:.3f}; diluted silica {(1 - limit) * sat / beta:.1f} mg/L: limit {limit:.3f}, drain {VP * (1 / limit - 1):.3f} m3/h",
              f"second pass off, silica {SI}: limit {off:.3f}, drain {VP * (1 / off - 1):.3f} m3/h"]
    out("l_revised", lines)


def winter_new():
    m = design_point(TW, new=True)
    rise = density(TW) * G * head(1.9) / 1e6
    return dict(kv_out=valve_kv(1.9, PS + rise - m["pf"]), kv_drain=valve_kv(VD, m["pc"]),
                kv_recycle=valve_kv(VR, m["pc"] - PS))


def main():
    setting, mw = winter_setting()
    duty()
    res = point(setting, mw)
    sw, ss = knobs(setting, res)
    valves(setting)
    suction()
    housing()
    lim = seals()
    vf = stopping()
    instruments()
    logic()
    cleaning()
    exercises()
    revised()
    rec = lambda v, u, n: dict(value=round(v, 4), unit=u, note=n, tag="computed",               # noqa: E731
                               source="companion/ch29/ch29_results.py", retrieved="2026-12-25")
    publish("ch29", {
        "pump_speed_ratio_winter": rec(sw, "", "speed / full speed of the 19-stage pump, winter, aged membranes"),
        "pump_speed_ratio_summer": rec(ss, "", "speed / full speed of the 19-stage pump, summer, aged membranes"),
        "summer_permeate_untouched_skid": rec(res[TS, 0]["permeate"], "m3/h", "permeate in summer, winter valve settings, full speed"),
        "summer_recovery_untouched_skid": rec(res[TS, 0]["recovery"], "", "recovery in summer, winter valve settings, full speed"),
        "highest_skid_pressure": rec(PS + density(TW) * G * head(0) / 1e6, "MPa gauge", "suction pressure + shut-off head, full speed"),
        "permeate_conductivity_alarm": rec(P.conductivity(lim), "uS/cm", "1.5 x summer permeate salinity as NaCl at 25 C"),
        "flush_volume_per_stop": rec(vf * 1000, "L", "permeate to flush one train to 100 mg/L, mixed-volume model"),
        "drain_flow_trip": rec(.47, "m3/h", "winter silica limit 0.721 at 1.2 m3/h permeate gives 0.464; rounded up; not for Kabul"),
        "cleaning_flow_stage_1": rec(4.0, "m3/h", "2.0 m3/h per housing x 2 housings"),
        "cleaning_tank_volume": rec(150.0, "L", "housings + pipes, rounded up"),
    })


if __name__ == "__main__":
    main()
