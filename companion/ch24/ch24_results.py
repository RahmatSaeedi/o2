"""Every printed number of chapter 24, the plot data and the handover.

    python companion/ch24/ch24_results.py
"""
from __future__ import annotations

import csv
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
from bookdata import ROOT, publish, read, write_output  # noqa: E402
import ch24_supply as S  # noqa: E402
import ch24_tests as T  # noqa: E402
from ch24_supply import CHI_G, D, ETA, P1, P2, P3, PATM, PATM_K  # noqa: E402
from steam import saturated, t_sat, wet  # noqa: E402

TODAY = "2026-12-25"
JACKET, NTOT = D("jacket_steam_flow"), D("sterilizers_total")
CASES = {
    "peak": (D("steam_peak_minute"), D("steam_peak_flow_sterilizer")),
    "mean": (D("steam_mean_hot_hours"), D("steam_mean_flow_sterilizer")),
    "jackets": (NTOT * JACKET, JACKET),
}


def states():
    out = ["saturation: p kPa, t C, hf, hfg, hg kJ/kg, vg m3/kg"]
    for p in (P1, 501.325, P2, P3, 150.0, 101.325, PATM, PATM_K, 10.0):
        s = saturated(p=p)
        out.append(f"{p:8.2f} {s.t:8.2f} {s.hf:8.1f} {s.hfg:8.1f} {s.hg:8.1f} {s.vg:8.4f}")
    h = wet(P2, D("supply_dryness")).h
    out.append(f"supply enthalpy at {P2:.0f} kPa, dryness {D('supply_dryness')}: {h:.1f} "
               f"(design: {D('supply_enthalpy')})")
    return out


def load_water():
    c, room = D("load_heat_capacity"), D("room_temperature")
    q = c * (D("exposure_temperature") - room)
    keep = D("retained_condensate_fraction")
    dry = S.water_dried(c, D("exposure_temperature"), D("pulse_low_pressure"))
    out = [f"heat of the load {q:.0f} kJ; drying capacity {dry:.2f} kg",
           "dryness  steam kg  water on load kg (retained share)"]
    for chi in (1.0, 0.97, 0.95, 0.90):
        m = S.water_for_heat(q, chi, P3)
        out.append(f"{chi:5.2f} {m:10.3f} {keep * m:10.3f}")
    unit = D("load_steel_per_unit") * D("steel_heat_capacity") + D("load_textile_per_unit") * D("textile_heat_capacity")
    one = S.water_dried(unit, D("exposure_temperature"), D("pulse_low_pressure"))
    own = keep * S.water_for_heat(unit * (D("exposure_temperature") - room), 1.0, P3)
    rate = D("steam_branch_heat_loss_per_metre") * D("steam_branch_length") * 3.6 / saturated(p=P1).hfg
    pause = D("exhaust_time") + D("drying_time") + D("air_time") + D("loading_time") + D("evacuation_time")
    slug = rate * pause / 60
    first = D("steam_pulse_masses")[0]
    area = math.pi / 4 * (D("steam_branch_inside_diameter") / 1000) ** 2
    out += [f"one unit: {unit:.2f} kJ/K, can evaporate {one:.3f} kg, keeps {own:.3f} kg of its own",
            f"room left for outside water {one - own:.3f} kg",
            f"branch condenses {rate:.4f} kg/h; pause {pause:.1f} min -> slug {slug:.3f} kg",
            f"length of pipe full of it {slug * saturated(p=P1).vf / area:.2f} m",
            f"slug / first pulse ({first} kg) = {slug / first:.4f}",
            f"mean dryness of slug + 0.99 steam {(first * 0.99) / (first + slug):.4f}",
            f"share of the slug that fills the room left {(one - own) / slug:.2f}",
            f"8 h of standing hot: {8 * rate:.2f} kg; the branch full of water holds "
            f"{D('steam_branch_length') * area / saturated(p=P1).vf:.2f} kg"]
    for n in (2, 3):
        left, kept, boiled = S.pack_with_slug(slug, unit, room, P3, n, D("pulse_approach_fraction"), keep,
                                              D("pulse_high_pressure"), D("pulse_low_pressure"))
        out.append(f"whole slug on one pack, {n} later evacuations: {slug:.3f} + own {kept:.3f} - boiled "
                   + " - ".join(f"{b:.3f}" for b in boiled) + f" = {left:.3f} kg before drying")
    return out


def droplets():
    s = saturated(p=P1)
    d = 0.40                                   # inside diameter of the generator; example only
    area = math.pi / 4 * d * d
    out = [f"viscosity {S.viscosity_dilute(s.t):.3e} Pa s; densities {1 / s.vf:.1f} {1 / s.vg:.3f}"]
    for flow in (20.0, D("generator_capacity"), D("steam_peak_minute") / D("generators_duty")):
        u = flow / 3600 * s.vg / area
        dd = S.stokes_diameter(u, P1)
        re = dd * u / s.vg / S.viscosity_dilute(s.t)
        out.append(f"flow {flow:6.1f} kg/h: rise {u:.4f} m/s, largest droplet {dd * 1e6:.1f} um, Re {re:.2f}")
    vap = D("generator_flash_reserve")
    out.append(f"flash reserve {vap:.2f} kg = {vap * s.vg:.3f} m3 of steam, water content "
               f"{D('generators_duty') * D('generator_water_content') * s.vf:.3f} m3")
    need = D("generator_flash_needed")
    out.append(f"largest shortage of the design day {need:.2f} kg = {need * s.vg:.2f} m3; normal steam of one generator "
               f"{D('generator_capacity') * s.vg / 60:.3f} m3/min over {D('generator_water_content') * s.vf:.3f} m3 of water")
    out.append("bend r = 30 mm, path 50 mm, gap 20 mm: cut diameter")
    a = math.pi / 4 * (D("steam_branch_inside_diameter") / 1000) ** 2
    for name, (_, q) in CASES.items():
        u = q / 3600 * s.vg / a
        dd = S.cut_diameter(u, 0.03, 0.05, 0.02, P1)
        out.append(f"  {name:8s} u {u:6.3f} m/s  accel/g {u * u / 0.03 / 9.80665:8.1f}  d {dd * 1e6:6.1f} um  "
                   f"Re {dd * u * 0.4 / s.vg / S.viscosity_dilute(s.t):.1f}")
    return out


def chain():
    out = ["case      main kg/h  branch kg/h  end of main  end of branch  separated"]
    for name, (m, b) in CASES.items():
        _, a, c, d = S.supply_chain(m, b)
        out.append(f"{name:9s}{m:9.2f}{b:12.3f}{a:13.4f}{c:14.4f}{d:12.4f}")
    q = D("steam_main_heat_loss_per_metre") * D("steam_main_length") * 3.6
    qb = D("steam_branch_heat_loss_per_metre") * D("steam_branch_length") * 3.6
    hfg = saturated(p=P1).hfg
    out += [f"main loses {q:.0f} kJ/h = {q / hfg:.3f} kg/h; branch {qb:.0f} kJ/h = {qb / hfg:.4f} kg/h",
            "water per 100 kg behind the separator: eta 0.95 0.80 0.50 "
            + "; ".join(f"{n} " + " ".join(f"{100 * (1 - S.separate(S.supply_chain(*c)[2], e)):.1f}" for e in (.95, .8, .5))
                        for n, c in CASES.items()),
            f"flow at which 0.99 falls to 0.95 in the main alone: {q / hfg / 0.04:.1f} kg/h"]
    rows = []
    for i in range(131):
        f = 5 * 10 ** (i / 130 * math.log10(160 / 5))
        x = S.dryness_after(CHI_G, D("steam_main_heat_loss_per_metre"), D("steam_main_length"), f, P1)
        rows.append((f, 100 * (1 - x), 100 * (1 - S.separate(x, ETA))))
    table("ch24-line", ("flow", "water", "sep"), rows)
    return out


def reduction():
    out = [f"dryness before the valve -> superheat K behind it, from {P1:.0f} kPa",
           f"dryness    to {P2:.0f}  to {P3:.1f}  to {PATM} (Herat)  {PATM_K} (Kabul)"]
    for x in (1.0, 0.9986, 0.9955, 0.98, 0.97, 0.96, 0.95):
        out.append(f"{x:7.4f} " + " ".join(f"{S.superheat(P1, x, p):10.1f}" for p in (P2, P3, PATM, PATM_K)))
    out.append("dryness that gives 0 K and 25 K at the atmosphere; superheat of dry steam")
    for name, pa in (("sea", 101.325), ("Herat", PATM), ("Kabul", PATM_K)):
        for p in (400.0, 501.325, 800.0):
            out.append(f"{name:6s} {p:7.1f} {S.dryness_for_superheat(p, pa, 0):.4f} "
                       f"{S.dryness_for_superheat(p, pa, 25):.4f} {S.superheat(p, 1.0, pa):6.1f}")
    lo, hi = 150.0, 500.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if S.superheat(mid, 1.0, PATM) < 25 else (lo, mid)
    out.append(f"dry steam gives exactly 25 K in Herat from {lo:.0f} kPa absolute, {lo - PATM:.0f} gauge")
    x = S.supply_chain(*CASES["peak"])[3]
    s = saturated(p=P1)
    h = s.hf + x * s.hfg
    extra = h - saturated(p=P3).hg
    out.append(f"peak, separated: h {h:.1f}, above hg at {P3} by {extra:.1f} kJ/kg"
               f" = {100 * extra / saturated(p=P3).hfg:.2f} % of hfg")
    # heat loss needed / available behind the valve
    st = S.throttle(P1, P2, chi1=x)
    cp = (h - saturated(p=P2).hg) / st.superheat
    for flow in (CASES["peak"][1], CASES["mean"][1]):
        fall = D("steam_branch_heat_loss_per_metre") * 3 * 3.6 / flow / cp
        out.append(f"3 m insulated pipe, {flow:.1f} kg/h: colder by {fall:.1f} K (cp {cp:.2f})")
    rows = []
    for i in range(101):
        p = 200 + 7 * i
        rows.append((p, S.dryness_for_superheat(p, PATM, 0), min(S.dryness_for_superheat(p, PATM, 25), 1.0)))
    table("ch24-window", ("p", "low", "high"), rows)
    return out


def flask_test():
    d = T.dryness_value(19, 81, 144, 0.632, 0.077)
    out = [f"published example: L {saturated(t=144).hfg:.1f}, D {d:.4f}",
           f"first term {(62 * (4.18 * .632 + .24)) / (saturated(t=144).hfg * .077):.4f}, "
           f"second {4.18 * 63 / saturated(t=144).hfg:.4f}"]
    ts, chi, mw = t_sat(P1), 0.97, 0.650
    mc = T.flask(chi, 18, 80, ts, mw)
    out.append(f"dryness {chi}, 18 -> 80 C, water {mw} kg, steam {ts:.1f} C: {mc:.5f} kg")
    out.append(f"  the test formula returns {T.dryness_value(18, 80, ts, mw, mc):.4f}")
    mr = 0.0774
    out.append(f"  rounded to {mr * 1000:.1f} g: D {T.dryness_value(18, 80, ts, mw, mr):.4f}")
    u = dict(t0=0.2, t1=0.5, ts=1.0, mw=0.0003, mc=0.00015, a=0.05)
    parts, total = T.dryness_uncertainty(18, 80, ts, mw, mr, u)
    out += [f"  u({k}) = {u[k]:<8} -> {v:.4f}" for k, v in parts.items()]
    rand = math.sqrt(sum(v * v for k, v in parts.items() if k != "a"))
    out += [f"  combined {total:.4f}; without the flask term {rand:.4f}",
            f"  mean of three, C_f and thermometers repeat their error: {T.mean_uncertainty(parts, 'a t0 t1 ts'.split()):.4f}"]
    cal = dict(parts, a=parts["a"] / 5)
    uc = T.mean_uncertainty(cal, "a t0 t1 ts".split())
    lo, hi = S.dryness_for_superheat(P1, PATM, 0), S.dryness_for_superheat(P1, PATM, 25)
    out.append(f"  C_f known to 0.01 kJ/K, same thermometers, mean of three: {uc:.4f}; limits {0.95 + 2 * uc:.3f} and {hi - 2 * uc:.3f}")
    good, one = T.dryness_uncertainty(18, 80, ts, mw, mr, dict(u, t0=0.1, t1=0.1, a=0.01))
    out.append(f"  C_f 0.01 kJ/K and thermometers 0.1 K, one test: {one:.4f}; limits {0.95 + 2 * one:.3f} and {hi - 2 * one:.3f}")
    te = T.flask_calibration(mw, 80, 20)
    out.append(f"  calibration: {mw} kg at 80 C into the flask at 20 C ends at {te:.2f} C, fall {80 - te:.2f} K; "
               f"u(C_f) {T.calibration_uncertainty(mw, 80, 20, .5, .2, .5):.4f} with 0.5/0.2/0.5 K, "
               f"{T.calibration_uncertainty(mw, 80, 20, .1, .1, .1):.4f} with 0.1 K")
    for p, b in ((400, 0.8), (500, 0.6), (800, 0.4)):
        m = T.choked_flow(p, t_sat(p), b)
        out.append(f"pitot {b} mm at {p} kPa: {m * 1000:.3f} g/s; 76 g in {0.076 / m / 60:.1f} min; "
                   f"5 W takes away {5 / (m * 2050):.0f} K")
    return out


def gas():
    room = D("room_temperature")
    out = ["dissolved air, mL per 100 g of water, counted at 22 C and local pressure"]
    for name, pa in (("Herat", PATM), ("Kabul", PATM_K)):
        for t in (room, 80.0, D("feed_tank_temperature")):
            n = T.dissolved_air(t, pa)
            out.append(f"{name:6s} {t:5.1f} C  dry gas {pa - S.p_sat(t):6.2f} kPa  {1000 * n:.4f} mmol/kg  "
                       f"{T.gas_volume(n * 0.1, room, pa):.2f} mL")
    for name, key, pa in (("Herat", "raw_carbon_dioxide", PATM), ("Kabul", "raw_carbon_dioxide_kabul", PATM_K)):
        out.append(f"CO2 {name} {D(key):.1f} mg/L -> {T.gas_volume(D(key) / 44010 * 0.1, room, pa):.2f} mL")
    for name, key, pa in (("Herat", "raw_carbon_dioxide", PATM), ("Kabul", "raw_carbon_dioxide_kabul", PATM_K)):
        air = T.dissolved_air(room, pa) * 0.1
        n = D(key) / 44010 * 0.1
        out.append(f"CO2 still gas over 100 g of condensate, {name}: " + ", ".join(
            f"{t:.0f} C {T.gas_volume(T.gas_left(n, air, t, pa), room, pa):.2f} mL" for t in (room, 65.0, 70.0)))
    out.append(f"Henry constants at {D('feed_tank_temperature'):.0f} C: N2 {T.henry('N2', D('feed_tank_temperature')) / 1e6:.2f}, "
               f"O2 {T.henry('O2', D('feed_tank_temperature')) / 1e6:.2f} GPa")
    share = D("makeup_water_design_day") / D("feed_water_design_day")
    out.append(f"make-up share of the feed {share:.3f}")
    y = T.moles_fraction(3.5, room, PATM)
    out.append(f"limit 3.5 mL per 100 g = mole fraction {y:.2e} in the steam")
    heat = D("steam_heating_mass")
    ml = 3.5 * heat * 10
    mol = ml * 1e-6 * PATM * 1000 / (T.R * (room + S.K))
    inside = T.gas_volume(mol, D("exposure_temperature"), P3)
    n_steam = D("chamber_volume") / saturated(p=P3).vg / T.M_W
    out += [f"steam of the last heating {heat} kg brings {ml:.0f} mL = {mol * 1000:.2f} mmol",
            f"in the chamber ({n_steam:.1f} mol steam): mean mole fraction {mol / n_steam:.1e}",
            f"at {P3} kPa, 134 C: {inside:.0f} mL = {inside / (math.pi / 4 * 0.4 ** 2) / 100:.1f} m of a 4 mm bore"]
    return out


def salt():
    boil, feed = D("generator_water_tds_limit"), D("feed_water_tds")
    out = [f"chloride share of NaCl {S.CL_IN_NACL:.4f}",
           "boiler mg/L separator solids mg/L chloride mg/L uS/cm blowdown/steam"]
    for b in (boil, 300.0):
        for e in (0.0, ETA):
            c = S.salt_in_steam(CHI_G, e, b)
            out.append(f"{b:8.0f} {e:9.2f} {c:11.3f} {c * S.CL_IN_NACL:12.4f} {c / 58.443 * 126.4:8.2f} {S.blowdown(feed, b):9.4f}")
    lim = S.boiler_tds_for(0.1, CHI_G, ETA, S.CL_IN_NACL)
    day = D("steam_design_day")
    out += [f"boiler solids for 0.1 mg/L chloride: {lim:.0f} mg/L",
            f"blowdown kg/d at 500: {S.blowdown(feed, boil) * day:.1f}; at 300: {S.blowdown(feed, 300) * day:.1f}",
            f"chloride if the separator takes only 0.90 / 0.50 of the salt, 300 mg/L: "
            f"{S.salt_in_steam(CHI_G, .9, 300) * S.CL_IN_NACL:.2f} / {S.salt_in_steam(CHI_G, .5, 300) * S.CL_IN_NACL:.2f} mg/L",
            f"separator needed at 500 mg/L: {1 - 0.1 / (S.CL_IN_NACL * (1 - CHI_G) * boil):.4f}"]
    return out


def revised():
    """Values of the revised design named in the text; the calculations stay on the first design."""
    p2, tds = read("revised_steam", "sterilizer_supply_pressure"), read("revised_steam", "generator_water_tds_limit")
    x = S.supply_chain(*CASES["peak"])[3]
    out = [f"reducing valve, peak flow, dryness {x:.4f} before it"]
    for p in (P2, p2):
        out.append(f"  {P1:.0f} -> {p:.0f} kPa: ratio {P1 / p:.2f}, superheat right behind the valve {S.superheat(P1, x, p):.1f} K; "
                   f"in the chamber {S.superheat(P1, x, P3):.1f} K")
    out.append(f"gauge pressure behind the valve, design pressure of chamber and jacket {D('chamber_design_pressure') * 1000:.0f} kPa gauge")
    for name, pa in (("Herat", PATM), ("Kabul", PATM_K)):
        out.append(f"  {name}: {P2:.0f} - {pa} = {P2 - pa:.1f}; {p2:.0f} - {pa} = {p2 - pa:.1f} kPa gauge")
    out.append(f"blowdown with the steam of the first design day: {S.blowdown(D('feed_water_tds'), D('generator_water_tds_limit')) * D('steam_design_day'):.1f}"
               f" -> {S.blowdown(D('feed_water_tds'), tds) * D('steam_design_day'):.1f} kg/d at {tds:.0f} mg/L")
    out.append(f"reserve of two generators, 800 -> 650 kPa: {D('generator_flash_reserve'):.2f} kg with the feed stopped, "
               f"{read('revised_steam', 'generator_steam_reserve'):.2f} kg with the feed water running")
    return out


def record():
    out = ["fault                                   T - T_sat(P) in the chamber, K"]
    x = S.supply_chain(*CASES["peak"])[3]
    out.append(f"steam entering, dryness {x:.4f} before valve {S.record_gap(P3, chi1=x):8.1f}")
    out.append(f"wet steam, dryness 0.90                  {S.record_gap(P3, chi1=0.90):8.1f}")
    for y in (T.moles_fraction(3.5, 22, PATM), 0.01, 0.034, 0.057):
        out.append(f"gas, mole fraction {y:.1e}              {S.record_gap(P3, y_gas=y):8.3f}")
    slope = (t_sat(P3 + 1) - t_sat(P3 - 1)) / 2
    u = math.hypot(0.5, slope * 3.0)
    out.append(f"slope {slope:.4f} K/kPa; u_c for 0.5 K and 3 kPa: {u:.2f} K; twice {2 * u:.2f} K")
    s3 = saturated(p=P3)
    coeff = S.R * (s3.t + S.K) ** 2 / (s3.hfg * 1000 * S.M_W)
    out.append(f"coefficient of y: ideal gas {coeff:.1f} K; slope x P {slope * P3:.1f} K")
    j = S.supply_chain(*CASES["jackets"])[3]
    out.append(f"holding phase, branch near jacket flow, separated {j:.4f}: h {wet(P1, j).h:.1f} against hg {s3.hg:.1f} at {P3}")
    lo, hi = 0.0, 0.2
    for _ in range(50):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if -S.record_gap(P3, y_gas=m) < 2 * u else (lo, m)
    out.append(f"smallest gas fraction seen: {lo:.4f}")
    out.append(f"samples for a fault present 5 % of the time, 95 % sure: {T.samples_needed(.05, .95):.1f}")
    out.append(f"three samples meet it with probability {1 - .95 ** 3:.3f}")
    out += ["", "steam per cycle: kJ/kg given to condensate at 134 C"]
    hf = saturated(p=P3).hf
    a, b = D("supply_enthalpy") - hf, wet(P1, x).h - hf
    out.append(f"design {a:.1f}, behind separator {b:.1f}, ratio {a / b:.4f}")
    return out


def exercises():
    """Answers of the worked examples and the exercises (own, invented numbers)."""
    s7 = saturated(p=700.0)
    out = [f"700 kPa: t {s7.t:.1f} hf {s7.hf:.1f} hfg {s7.hfg:.1f} hg {s7.hg:.1f}"]
    for m in (60.0, 15.0):
        x = S.dryness_after(0.98, 30.0, 50.0, m, 700.0)
        out.append(f"E1 flow {m}: {30 * 50 * 3.6:.0f} kJ/h, dryness {x:.4f}, separated {S.separate(x, .9):.4f}")
    out.append(f"E2 700 -> Kabul: 25 K at {S.dryness_for_superheat(700, PATM_K, 25):.4f}, "
               f"0 K at {S.dryness_for_superheat(700, PATM_K, 0):.4f}")
    out.append(f"   h at +25 K {S.vapour(PATM_K, t_sat(PATM_K) + 25).h:.1f}; "
               f"hg {saturated(p=PATM_K).hg:.1f}; T_sat {t_sat(PATM_K):.2f}")
    s = saturated(p=600.0)
    d = T.dryness_value(16, 78, s.t, 0.640, 0.0790)
    out.append(f"E3 600 kPa ts {s.t:.1f} hf {s.hf:.1f} L {s.hfg:.1f}: D {d:.4f}")
    out.append(f"   first {(62 * (4.18 * .64 + .24)) / (s.hfg * .079):.4f} second {4.18 * (s.t - 78) / s.hfg:.4f}")
    h = S.vapour(PATM, 110.0).h
    out.append(f"   tube 110.0 C, Herat: superheat {110 - t_sat(PATM):.1f} h {h:.1f} dryness {(h - s.hf) / s.hfg:.4f}")
    out.append(f"X dryness 0.92, eta 0.90: {S.separate(.92, .9):.4f}; mass ratio {0.97 / 0.90:.3f}")
    out.append(f"X superheat 400 -> Herat of dryness 0.98: {S.superheat(400, .98, PATM):.1f}; h {wet(400, .98).h:.1f}")
    out.append(f"X burette 9 mL, 240 mL: {900 / 240:.2f}")
    out.append(f"X salt 400 mg/L: {S.salt_in_steam(.98, .9, 400):.2f}, chloride {S.salt_in_steam(.98, .9, 400) * S.CL_IN_NACL:.3f}")
    out.append(f"X samples 10 %: {T.samples_needed(.1, .95):.1f}; 5 x loss, mean flow: "
               f"{S.dryness_after(.99, 5 * D('steam_main_heat_loss_per_metre'), 40, CASES['mean'][0], P1):.3f}")
    return out


def table(name, head, rows):
    with open(os.path.join(ROOT, "diagrams", "data", name + ".csv"), "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows([[f"{v:.6g}" for v in r] for r in rows])


def fold(line, width=78):
    """Long result lines are folded; an empty line stays."""
    return textwrap.wrap(line, width, subsequent_indent="    ", drop_whitespace=False) if len(line) > width else [line]


def handover():
    def rec(v, unit, note, tag="computed"):
        return dict(value=v, unit=unit, note=note, tag=tag, source="companion/ch24/ch24_results.py", retrieved=TODAY)

    m, p = S.supply_chain(*CASES["mean"]), S.supply_chain(*CASES["peak"])
    publish("ch24", {
        "generator_outlet_dryness": rec(CHI_G, "", "dryness at the generator outlet, teaching assumption", "assumed"),
        "separator_efficiency": rec(ETA, "", "share of the water removed by a separator, teaching assumption", "assumed"),
        "dryness_before_separator_mean": rec(round(m[2], 4), "", "end of the branch, mean flow, no drains"),
        "dryness_before_separator_peak": rec(round(p[2], 4), "", "end of the branch, peak flow, no drains"),
        "dryness_after_separator_mean": rec(round(m[3], 4), "", "before the reducing valve, mean flow"),
        "dryness_after_separator_peak": rec(round(p[3], 4), "", "before the reducing valve, peak flow"),
        "generator_tds_for_chloride_limit": rec(round(S.boiler_tds_for(0.1, CHI_G, ETA, S.CL_IN_NACL), 0), "mg/L",
                                                "generator water that gives 0.1 mg/L chloride in condensate, all solids NaCl"),
    })


if __name__ == "__main__":
    for f in (states, load_water, droplets, chain, reduction, flask_test, gas, salt, revised, record, exercises):
        print("==", f.__name__)
        write_output(__file__, f.__name__, [w for line in f() for w in fold(line)])
    handover()
