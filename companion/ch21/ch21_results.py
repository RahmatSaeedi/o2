"""Chapter 21: every printed number and the data of the figures.

    python companion/ch21/ch21_results.py
"""
import math
import os
import textwrap

import ch21_lines as L
import ch21_pump as Q
from bookdata import publish, read, write_output
from ch21_pump import D, P_ATM, P_ATM_K, P_EXP, P_HIGH, P_LOW, V, p_sat, saturated, t_sat

DATA = os.path.join(os.path.dirname(os.path.dirname(Q.HERE)), "diagrams", "data")
NAME = 60.0            # m3/h, nominal pump of the offer


def save(name, head, rows):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, f"ch21-{name}.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(",".join(head) + "\n")
        for r in rows:
            fh.write(",".join(f"{v:.6g}" for v in r) + "\n")


def wrap(lines):
    out = []
    for s in lines:
        out += textwrap.wrap(s, 77, subsequent_indent="      ", drop_whitespace=True) if len(s) > 78 else [s]
    return out


def pump_part():
    s0 = NAME / 60
    out = ["b. constant suction flow",
           f"  V {V:.5f} m3; Herat {P_ATM} kPa: ln {math.log(P_ATM / P_LOW):.4f},"
           f" flow {Q.flow_needed(V, Q.T_EV, P_ATM, P_LOW):.3f} m3/h",
           f"  Kabul {P_ATM_K}: ln {math.log(P_ATM_K / P_LOW):.4f},"
           f" flow {Q.flow_needed(V, Q.T_EV, P_ATM_K, P_LOW):.3f} m3/h",
           f"  60 m3/h: time {Q.pumpdown_time(V, s0, P_ATM, P_LOW):.3f} min,"
           f" V/S0 {V / s0 * 60:.1f} s, halving {V / s0 * 60 * math.log(2):.1f} s",
           "c. catalogue pump LEM 50, 3500 rpm",
           f"  fit up to 20 kPa: S0 {Q.S_FIT:.1f} m3/h, Pu {Q.PU_15:.2f} kPa,"
           f" Psat(15) {p_sat(15):.3f}, excess {Q.EXCESS:.2f}"]
    for p, s, w in Q.catalogue():
        iso = Q.isothermal_power(s, p, 101.325)
        out.append(f"  P {p:5.1f}: read {s:5.1f}, law {Q.S_FIT * (1 - Q.PU_15 / p):5.1f} m3/h;"
                   f" power {w:.2f}, isothermal {iso:.3f} kW, share {iso / w:.2f}")
    out += [f"  90 to 10 kPa: law {Q.pumpdown_time(V, Q.S_FIT / 60, 90, 10, Q.PU_15):.3f} min,"
            f" curve {Q.by_catalogue(V, 90, 10):.3f} min",
            f"  largest isothermal power at P/e: {P_ATM / math.e:.1f} kPa (Herat), {101.325 / math.e:.1f}"
            f" (sea level); 60 m3/h: {NAME / 3600 * P_ATM / math.e:.3f} kW",
            f"  part of the 3 kW motor: {NAME / 3600 * P_ATM / math.e / Q.POWER:.3f}",
            "d. water of the pump, 60 m3/h, 90.75 or 81.58 to 10 kPa",
            f"  all the water through the pump (leaflet): {Q.TOTAL_60:.1f} L/min",
            f"  leaving water warmer than fresh by {Q.outlet_temperature(0):.2f} K at 5 L/min and 3 kW;"
            f" entering water by {Q.inlet_temperature(0):.2f} K"]
    for dt, mu in Q.MAKE_UP:
        share = mu * 1000 / 60 / Q.TOTAL_60
        out.append(f"  leaflet: fresh {mu:.2f} m3/h, {dt} K warmer: power by the mixing formula"
                   f" {dt * mu * 1000 / 3600 * Q.CP / (1 - share):.2f} kW")
    out += ["  case              fresh  in    out   Psat   Pu    S(10)  time   S0 for 2.5"]
    table = {}
    for name, tf, pa, fr in (("Herat winter", 10, P_ATM, 5), ("SHTM limit 15", 15, P_ATM, 5),
                             ("Herat summer", 26, P_ATM, 5), ("summer once thr.", 26, P_ATM, Q.TOTAL_60),
                             ("summer 2.5 L/min", 26, P_ATM, 2.5),
                             ("Kabul winter", 8, P_ATM_K, 5), ("Kabul summer", 22, P_ATM_K, 5)):
        tr = Q.inlet_temperature(tf, fr)
        pu = Q.lowest_pressure(tr)
        t = Q.pumpdown_time(V, s0, pa, P_LOW, pu)
        need = Q.required(tf, pa, fr)
        table[name] = (tr, pu, t, need)
        out.append(f"  {name:17s} {tf:4.0f}  {tr:5.1f} {Q.outlet_temperature(tf, fr):5.1f}  {p_sat(tr):5.2f}  {pu:5.2f}"
                   f"  {NAME * (1 - pu / P_LOW):5.1f}  {t:5.2f}  {need:5.1f}")
    out += [f"  strict: ring as warm as the leaving water: test 15 C becomes"
            f" {15 + 1.89 * 60 / (Q.TOTAL_60 * Q.CP):.1f} C, rest {Q.PU_15 - p_sat(15 + 1.89 * 60 / (Q.TOTAL_60 * Q.CP)):.2f} kPa,"
            f" summer Pu {Q.lowest_pressure_strict(Q.outlet_temperature(26)):.2f} kPa",
            f"  steam that reaches the pump: 0.05 kg/min warms the leaving water by "
            f"{0.05 * (saturated(p=10).hg - Q.CP * 40) / (Q.FRESH * Q.CP):.1f} K",
            f"  entering water at which 10 kPa is the lowest pressure: {t_sat(P_LOW - Q.EXCESS):.1f} C"]
    rows = []
    for i in range(0, 241):
        t = i / 60
        def p(pu):
            return pu + (P_ATM - pu) * math.exp(-s0 / V * t)
        rows.append((t, p(0), p(table["Herat winter"][1]), p(table["Herat summer"][1])))
    save("pumpdown", ["t", "ideal", "winter", "summer"], rows)
    grid = [3 * (100 / 3) ** (i / 120) for i in range(121)]
    save("curve", ["P", "S15", "Swinter", "Ssummer"],
         [(p, Q.S_FIT * (1 - Q.PU_15 / p),
           Q.S_FIT * (1 - table["Herat winter"][1] / p),
           max(0, Q.S_FIT * (1 - table["Herat summer"][1] / p))) for p in grid])
    save("points", ["P", "S", "W"], Q.catalogue())
    save("power", ["P", "iso"], [(p, Q.isothermal_power(Q.S_FIT * (1 - Q.PU_15 / p), p, 101.325)) for p in grid])
    write_output(__file__, "pump", wrap(out))
    return table


def line_part():
    m1c = L.condensed(L.PULSES[0], P_HIGH)
    m2c = L.condensed(L.PULSES[1], P_HIGH)
    m3c = L.condensed(L.PULSES[2], P_HIGH)
    m4c = L.HEAT - V * (L.rho_g(P_EXP) - L.rho_g(P_LOW))
    ev = {"second": L.vapour(P_HIGH, m1c), "third": L.vapour(P_HIGH, m2c), "last": L.vapour(P_EXP, m4c)}
    out = [f"R air {L.R_AIR:.1f}, steam {L.R_ST:.1f} J/(kg K)",
           "steam densities kg/m3: " + ", ".join(f"{p:.2f} kPa {L.rho_g(p):.4f}" for p in (P_EXP, P_HIGH, P_ATM, P_LOW)),
           f"condensed per admission kg: {m1c:.3f} {m2c:.3f} {m3c:.3f} {m4c:.3f}"]
    for k, (a, b) in ev.items():
        out.append(f"  {k} evacuation: above atm {a:.3f} kg, below {b:.3f} kg")
    m = ev["second"][1]
    vol = m * saturated(p=P_LOW).vg
    out += [f"  volume of {m:.3f} kg at 10 kPa: {vol:.1f} m3, pump alone needs {vol / 2.5 * 60:.0f} m3/h",
            "e. suction line 6 m, K 8: air 60 m3/h at 10 kPa, 22 C; steam of the second evacuation"]
    flow = m / 150
    for dn in L.PIPES:
        u, re, f, x = L.air_line(NAME, dn)
        us, res, fs, dps = L.steam_line(flow, dn)
        uc, rec, fc, dpc = L.steam_line(flow, dn, length=L.SHORT, k=L.K_SHORT)
        out.append(f"  {dn} {L.PIPES[dn]} mm: air u {u:5.1f} Re {re:6.0f} f {f:.4f} loss {100 * x:5.2f} %;"
                   f" steam u {us:5.1f} Re {res:.0f}")
        out.append(f"       f {fs:.4f} drop {dps:.2f} kPa, short line {dpc:.2f} kPa,"
                   f" T_sat behind it {t_sat(P_LOW - dpc) if dpc < 9 else 0:.1f} C")
    out.append(f"  water pocket 0.5 m: {L.RHO_W * L.G * .5 / 1000:.2f} kPa; steam flow {flow * 1000:.2f} g/s")
    dpc = L.steam_line(flow, "DN50", length=L.SHORT, k=L.K_SHORT)[3]
    pc = P_LOW - dpc
    out.append("f. condenser of the second evacuation, 2.5 min")
    for t_in, tag in ((26, "summer"), (10, "winter")):
        ts, h, q, to, w, a = L.condenser_duty(pc, t_in, m, 2.5)
        out.append(f"  {tag}: P {pc:.2f} kPa, Tsat {ts:.1f}, h {h:.0f} kJ/kg, Q {q:.1f} kW, out {to:.1f} C,"
                   f" {w:.1f} L/min, {a:.2f} m2")
        out.append(f"     water per kg steam {h / (Q.CP * (to - t_in)):.1f}; if it could leave at 60 C"
                   f" {h / (Q.CP * (60 - t_in)):.1f}")
    ts, h, q, to, w, a = L.condenser_duty(pc, 26, m, 2.5)
    below = sum(b for _, b in ev.values())
    above = sum(a_ for a_, _ in ev.values())
    drain = (1 - L.KEEP) * (m1c + m2c + m3c + m4c)
    cw = below * h / (Q.CP * (to - 26))
    s1 = saturated(p=P_HIGH)
    hot = above * (s1.hg - Q.CP * 60) + drain * (s1.hf - Q.CP * 60)
    room = cw * Q.CP * (60 - to)
    kept = [L.KEEP * m_ for m_ in (m1c, m2c, m4c)]
    early, late = (sum(L.condenser_water(k_, e_) for k_ in kept) for e_ in (False, True))
    vap = p_sat(26 + L.APPROACH)
    pu_s = Q.lowest_pressure(Q.inlet_temperature(26))
    in_flow = NAME * (1 - pu_s / pc)
    last = ev["last"][0]
    heat_last = last * (saturated(p=P_EXP).hg - Q.CP * 60)
    ring = D("vacuum_pump_fresh_water") * D("vacuum_pump_time_per_cycle")
    one = below * h / (Q.CP * 34)
    out += [f"  one cycle: below atm {below:.2f} kg, above {above:.2f} kg, drained water {drain:.2f} kg",
            f"  condenser water {cw:.0f} L leaving at {to:.1f} C (would be {one:.0f} L at 60 C)",
            f"  heat above 60 C of the rest {hot:.0f} kJ; the warm condenser water can take {room:.0f} kJ",
            f"  separate cooling of the rest: {hot / (Q.CP * 34):.0f} L; total then {cw + hot / Q.CP / 34:.0f} L",
            f"  design value {D('exhaust_cooling_water_per_cycle')} L; seal water {D('vacuum_pump_water_per_cycle')} L"]
    out += [f"  in small pressure steps, water never above 60 C: {early:.0f} L if the retained water boils off on the way,"
            f" {late:.0f} L if it all boils at 10 kPa; with separate cooling of the rest {early + hot / Q.CP / 34:.0f}"
            f" to {late + hot / Q.CP / 34:.0f} L",
            f"  last direct exhaust: {last:.2f} kg, {heat_last:.0f} kJ above 60 C, water of 40 C needed at once:"
            f" {heat_last / (Q.CP * 20):.0f} L",
            f"  ring water of one cycle {ring:.1f} L leaves at {Q.outlet_temperature(26):.1f} C, can take"
            f" {ring * Q.CP * (60 - Q.outlet_temperature(26)):.0f} kJ up to 60 C",
            f"  vapour that goes to the pump: 31 C, {vap:.2f} kPa, share {vap / pc:.2f};"
            f" at {in_flow:.0f} m3/h {in_flow / 60 * L.rho_g(vap) * 1000:.0f} g/min"]
    # drain
    out.append("g. drain")
    sat100, sat150 = saturated(p=P_ATM), saturated(p=P_HIGH)
    for t_lim in (60, 43):
        for t_in in (26, 10):
            out.append(f"  limit {t_lim}, water {t_in}: per kg steam {L.water_per_kg(sat100.hg, t_lim, t_in):.1f},"
                       f" per kg water of 150 kPa {L.water_per_kg(sat150.hf, t_lim, t_in):.2f} kg")
    out += [f"  hg(atm) {sat100.hg:.1f}, hf(150) {sat150.hf:.1f}, T {sat150.t:.1f}",
            f"  lift of water into an evacuated chamber: Herat {(P_ATM - P_LOW) * 1000 / L.RHO_W / L.G:.2f} m,"
            f" Kabul {(P_ATM_K - P_LOW) * 1000 / L.RHO_W / L.G:.2f} m"]
    # leak
    out.append("h. leak")
    s0 = 1.0
    for r in (0.13, 0.26, 1.3, 2.6, 5.0):
        mm, dia = L.leak_hole(r)
        pu = Q.lowest_pressure(Q.inlet_temperature(26))
        out.append(f"  rise {r} kPa/min: {mm * 1000:.4f} g/s, hole {dia:.2f} mm; end pressure up by {r * V / s0:.3f} kPa;"
                   f" time {Q.pumpdown_time(V, 1.0, P_ATM, P_LOW, pu, r):.2f}")
    # steam through the inlet valve
    out.append("i. valves")
    flux = L.choked_flux(D("sterilizer_supply_pressure"), t_sat(400), L.R_ST, 1.3)
    kg = L.PULSES[0] / 90
    a = kg / flux
    out += [f"  choke factor 1.3: {L.choke(1.3):.4f}, 1.4: {L.choke(1.4):.4f}; critical ratio 1.3 {L.critical_ratio(1.3):.4f},"
            f" 1.4 {L.critical_ratio(1.4):.4f}",
            f"  inlet: 400 kPa, {t_sat(400):.1f} C, flux {flux:.0f} kg/(s m2), {kg * 1000:.1f} g/s, area {a * 1e6:.0f} mm2,"
            f" d {math.sqrt(4 * a / math.pi) * 1000:.1f} mm; choked below {400 * L.critical_ratio(1.3):.0f} kPa",
            f"  pressure rate in a pulse {(P_HIGH - P_LOW) / 90:.2f} kPa/s; 2 s late: {2 * (P_HIGH - P_LOW) / 90:.1f} kPa,"
            f" T {t_sat(P_HIGH):.1f} to {t_sat(P_HIGH + 2 * (P_HIGH - P_LOW) / 90):.1f} C",
            f"  water leg 0.30 m: {L.RHO_W * L.G * .3 / 1000:.2f} kPa; at 134 C {t_sat(P_EXP + L.RHO_W * L.G * .3 / 1000) - 134:.2f} K"]
    v_air = V * (P_ATM - P_LOW) / P_ATM
    out.append(f"  filtered air {v_air:.3f} m3 in 2 min: {v_air * 30:.1f} m3/h; mass share of pump time {30.5 / 56:.3f},"
               f" four machines need {4 * 30.5 / 56:.2f} pumps")
    aex = 3e-4
    tau = V / (aex * L.choke(1.3) * math.sqrt(L.R_ST * 407.15))
    pc2 = P_ATM / L.critical_ratio(1.3)
    ge = L.choked_flux(P_EXP, 134, L.R_ST, 1.3)
    out.append(f"  direct exhaust 300 mm2 at 304.2 kPa: flux {ge:.0f} kg/(s m2), {ge * aex * 1000:.0f} g/s,"
               f" in DN50 {ge * aex / L.rho_g(P_EXP) / (math.pi / 4 * .0548 ** 2):.0f} m/s;"
               f" area of DN50 {math.pi / 4 * 54.8 ** 2:.0f} mm2")
    out.append(f"  exhaust 300 mm2: tau {tau:.2f} s, choked to {pc2:.0f} kPa in {tau * math.log(P_EXP / pc2):.1f} s")
    write_output(__file__, "lines", wrap(out))
    return ev, dpc


def decision(table):
    out = ["k. final sizing: DN50 line, leak at the limit, fresh water 5 L/min, total water scaled"]
    x = L.air_line(80, "DN50")[3]
    cases = (("Herat summer", 26, P_ATM), ("Herat winter", 10, P_ATM), ("Kabul summer", 22, P_ATM_K))

    def time(s, water, p_atm, p2, tol=1.0, strict=False, power=Q.POWER):
        if strict:
            pu = Q.lowest_pressure_strict(Q.outlet_temperature(water, power=power)) / (1 - x)
        else:
            pu = Q.lowest_pressure(Q.inlet_temperature(water, power=power, total=Q.total_water(s))) / (1 - x)
        return Q.pumpdown_time(V, tol * s / 60 * (1 - x), p_atm, p2, pu, 0.13), pu + 0.13 * V / (s / 60 * (1 - x))

    out.append(f"  line loss {100 * x:.2f} %; columns: entering water, end pressure, time to 10,"
               " the same at -10 %, time to 7")
    for s in (60, 70, 80):
        for tag, water, pa in cases:
            t, end = time(s, water, pa, 10)
            out.append(f"  {s} m3/h {tag:12s} {Q.inlet_temperature(water, total=Q.total_water(s)):5.1f} C {end:5.2f} kPa {t:5.2f}"
                       f" {time(s, water, pa, 10, .9)[0]:5.2f} {time(s, water, pa, 7)[0]:5.2f} min")
        out.append(f"  {s} m3/h strict, Herat summer: {time(s, 26, P_ATM, 10, 1, True)[0]:.2f}"
                   f" {time(s, 26, P_ATM, 10, .9, True)[0]:.2f} {time(s, 26, P_ATM, 7, 1, True)[0]:.2f} min")

    def needed(**how):
        lo, hi = 50.0, 120.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if time(mid, 26, P_ATM, 10, **how)[0] > 2.5 else (lo, mid)
        return hi
    need = needed()
    gas = 308.15 / 363.15
    out += [f"  summer: needed S0 {need:.1f} m3/h, with 10 % tolerance {need / .9:.1f}",
            f"  with 1.9 kW {needed(power=1.9):.1f}, tolerance {needed(power=1.9) / .9:.1f}; strict {needed(strict=True):.1f},"
            f" tolerance {needed(strict=True) / .9:.1f}",
            f"  chamber gas 90 C, 35 C at the pump: time x {gas:.2f}, S0 {need * gas:.1f}, with tolerance {need * gas / .9:.1f}"]
    for w in (0.0, 1.9, 3.0):
        out.append(f"  heat into the water {w} kW, 5 L/min, 26 C, pump 60: S0 {Q.required(26, power=w):.1f} m3/h")
    out.append(f"  80 m3/h with water of 15 C at 10 kPa: {80 * (1 - Q.PU_15 / P_LOW):.0f} m3/h")
    publish("ch21", {"vacuum_pump_nominal_flow_summer": dict(
        value=round(need, 1), unit="m3/h", tag="computed", retrieved="2026-12-25",
        note="nominal suction flow (water 15 C) for 90.75 to 10 kPa in 2.5 min; fresh water 5 L/min at 26 C, 3 kW, "
             "DN50 line, leak at the test limit, no tolerance",
        source="companion/ch21/ch21_results.py")})
    write_output(__file__, "decision", wrap(out))
    rows = [(t, 7 + .13 * t, 7 + .8 * (1 - math.exp(-t / 2.5)), 7 + .13 * t + .8 * (1 - math.exp(-t / 2.5)))
            for t in [i / 4 for i in range(61)]]
    save("leak", ["t", "leak", "water", "both"], rows)


def exercises():
    out = ["examples and exercises"]
    tr = Q.inlet_temperature(18, 3, 1.5, 5)
    pu = Q.lowest_pressure(tr)
    out += [f"  exm small: leaving {Q.outlet_temperature(18, 3, 1.5):.1f} C, entering {tr:.1f} C, Psat {p_sat(tr):.2f}, Pu {pu:.2f}, flow {Q.flow_needed(.3, 2, P_ATM_K, 8, pu):.1f}"
            f" (to 10 kPa {Q.flow_needed(.3, 2, P_ATM_K, 10, pu):.1f}, ideal {Q.flow_needed(.3, 2, P_ATM_K, 10):.1f}),"
            f" ideal {Q.flow_needed(.3, 2, P_ATM_K, 8):.1f} m3/h, ln {math.log((P_ATM_K - pu) / (8 - pu)):.3f}"]
    m = .3 * 200 / 60 / (L.R_AIR * 295.15)
    a = m / L.choked_flux(P_ATM_K, 22, L.R_AIR, 1.4)
    out.append(f"  exm hole: {m:.3e} kg/s, {a:.3e} m2, {math.sqrt(4 * a / math.pi) * 1000:.2f} mm")
    for p in (20, 7):
        r = L.condenser_duty(p, 26, 1, 2.5)
        out.append(f"  exm deep: {p} kPa, Tsat {r[0]:.1f}, h {r[1]:.0f}, water {r[4]:.1f} L/min")
    hf = saturated(p=150).hf
    pu6 = p_sat(41) + Q.EXCESS
    pu8 = p_sat(12 + 8.6) + Q.EXCESS
    f = 350 / 400 * math.sqrt((t_sat(400) + 273.15) / (t_sat(350) + 273.15))
    out += [f"  self-test: box {Q.flow_needed(.58806, 2.5, P_ATM, P_LOW):.1f} m3/h; half water: leaving {Q.outlet_temperature(26, 2.5):.1f},"
            f" entering {Q.inlet_temperature(26, 2.5):.1f} C",
            f"  1: {.4 / .5 * math.log(5):.2f} min;  3: {L.water_per_kg(hf, 43, 22):.2f} kg/kg, {5 * L.water_per_kg(hf, 43, 22):.1f} kg",
            f"  4: {6 + L.RHO_W * L.G * .8 / 1000:.1f} kPa;  5: Tsat(350) {t_sat(350):.1f}, factor {f:.3f}, {90 / f:.0f} s",
            f"  6: Psat(41) {p_sat(41):.2f}, Pu {pu6:.2f}, {Q.pumpdown_time(V, 1, P_ATM, P_LOW, pu6):.2f} min;"
            f" fresh water that gives 41 C: {43 / (15 + 43 / Q.TOTAL_60):.2f} L/min",
            f"  7: {Q.pumpdown_time(V, 40 / 60, P_ATM, P_LOW, Q.lowest_pressure(Q.inlet_temperature(26, total=Q.total_water(80)))):.2f} min",
            f"  8: Psat {p_sat(20.6):.2f}, Pu {pu8:.2f}, {Q.flow_needed(V, 2.5, P_ATM, P_LOW, pu8):.1f} m3/h,"
            f" with tolerance {Q.flow_needed(V, 2.5, P_ATM, P_LOW, pu8) / .9:.1f}"]
    write_output(__file__, "exercises", wrap(out))


def revised():
    """What the revised design changes for this chapter; the values are read, the chapter keeps the first design."""
    r = lambda key: read("revised_steam", key)                                             # noqa: E731
    need = L.PULSES[0] / 90
    p2, first = r("sterilizer_supply_pressure"), D("sterilizer_supply_pressure")
    area = {p: need / L.choked_flux(p, t_sat(p), L.R_ST, 1.3) * 1e6 for p in (first, p2)}
    pump, busy = r("vacuum_pump_time_per_cycle"), r("sterilizer_occupied_time")
    pu = Q.lowest_pressure(Q.inlet_temperature(26, total=Q.total_water(80)))
    top = max(w for _, _, w in Q.catalogue())
    at10 = [w for p, _, w in Q.catalogue() if p == 10][0]
    crush = read("revised_vessel", "jacket_collapse_pressure_empty") * 1000
    out = ["revised design",
           f"  inlet valve, first pulse in 90 s, eq choked: {area[first]:.1f} mm2 at {first:.0f} kPa,"
           f" {area[p2]:.1f} mm2 at {p2:.0f} kPa ({t_sat(p2):.1f} C); choked below {p2 * L.critical_ratio(1.3):.0f} kPa",
           f"  with a coefficient 0.8: {area[first] / .8:.1f} and {area[p2] / .8:.1f} mm2",
           f"  {p2:.0f} kPa absolute = {p2 - P_ATM:.0f} gauge in Herat, {p2 - P_ATM_K:.0f} in Kabul;"
           f" {first:.0f} = {first - P_ATM:.0f} and {first - P_ATM_K:.0f}",
           f"  pump {pump} min of {busy}: 4 machines {4 * pump / busy:.3f} pumps, 5 machines {5 * pump / busy:.3f}",
           f"  seal water {pump * Q.FRESH:.1f} L per cycle (published {r('seal_water_per_cycle')})",
           f"  evacuation from {P_HIGH:.0f} kPa, all gas pumped: ideal {Q.flow_needed(V, Q.T_EV, P_HIGH, P_LOW):.1f} m3/h;"
           f" pump 80 in summer {Q.pumpdown_time(V, 80 / 60, P_HIGH, P_LOW, pu):.2f} min",
           f"  motor of the pump 80, scaled from the curve: {top * 80 / Q.S_FIT:.2f} kW at the top,"
           f" {at10 * 80 / Q.S_FIT:.2f} kW at 10 kPa",
           f"  corroded jacket collapses at {crush:.0f} kPa: {crush / P_ATM:.2f} x Herat, {crush / 101.325:.2f} x sea level"]
    write_output(__file__, "revised", wrap(out))


if __name__ == "__main__":
    exercises()
    t = pump_part()
    line_part()
    decision(t)
    revised()
