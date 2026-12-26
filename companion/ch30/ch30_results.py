"""Chapter 30: every printed number, and the CSV files of the figures.   python companion/ch30/ch30_results.py"""
import csv
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import ch30_loop as L                                                # noqa: E402
import ch30_tank as T                                                # noqa: E402
import ch30_water as W                                               # noqa: E402
import bookdata                                                      # noqa: E402
from bookdata import constant, publish                # noqa: E402
from ch06.ch06_flow import water                                    # noqa: E402
from steam import p_sat, liquid                                     # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
d = T.d
P = T.plant()


def write_output(program, name, lines):
    """Long lines are folded: the printed page is 78 characters wide."""
    bookdata.write_output(program, name, [p for s in lines for p in textwrap.wrap(s, 78, subsequent_indent="      ", drop_whitespace=False)])


def table(name, head, rows):
    with open(os.path.join(DATA, f"ch30-{name}.csv"), "w", newline="\n", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows([[f"{x:.5g}" if isinstance(x, float) else x for x in r] for r in rows])


def demand():
    out = [" h  makeup   rinse dialysis  conc2     use  missing"]
    out += [f"{h:2d} {P['makeup'][h]:7.4f} {P['rinse'][h]:7.4f} {P['dialysis'][h]:8.4f} {P['concentrate2'][h]:6.4f} {P['use'][h]:7.4f} {P['deficit'][h]:8.4f}"
            for h in range(24)]
    for k in ("makeup", "rinse", "dialysis", "concentrate2", "use"):
        out.append(f"day {k:13s} {sum(P[k]):7.3f} m3")
    out += [f"train {P['q1']} m3/h, {24 * P['q1']:.1f} m3/d, running {P['day'] / P['q1']:.2f} h, hours with use > train: {sum(x > P['q1'] for x in P['use'])}"]
    table("demand", ["h", "dialysis", "concentrate", "rinse", "makeup", "use", "train", "level"],
          [[h, *(P[k][h % 24] * 1.03 for k in ("dialysis", "concentrate2", "rinse", "makeup")), P["use"][h % 24], P["q1"],
            P["usable"] - P["deficit"][h - 1] ] for h in range(25)])
    write_output(__file__, "a_demand", out)


def tank():
    q = P["q1"]
    s, cum = 0.0, [[0, 0.0]]
    for h in range(24):
        s += P["use"][h] - q
        cum.append([h + 1, s])
    table("cumulative", ["h", "s"], cum)
    worst, at = T.true_worst(P["use"], q, 4)
    out = [f"balancing {P['balance']:.4f}  (cumulative curves {T.rippl(P['use'], q):.4f})", f"reserve 4 h {P['reserve']:.4f}",
           f"sum {P['balance'] + P['reserve']:.4f}  / 0.85 = {(P['balance'] + P['reserve']) / .85:.3f}  nominal {P['nominal']}  usable {P['usable']}",
           f"margin {P['usable'] - P['balance'] - P['reserve']:.3f}",
           f"cumulative curve: S(8 h) {cum[8][1]:.2f}, S(20 h) {cum[20][1]:.2f}, S(24 h) {cum[24][1]:.2f}; use from 8 to 20 h {sum(P['use'][8:20]):.2f}",
           f"worst real outage of 4 h: {worst:.3f} m3, starts at {at}", f"residence {P['residence']:.3f} h, changes a day {24 / P['residence']:.2f}"]
    rows = []
    names = {8.5: "two tanks", 8.0: "two, 0.5 low", 4.25: "one tank", 17.0: "twice as large"}
    for v, name in names.items():
        a = [T.autonomy(P["use"], q, v, h) for h in range(24)]
        out.append(f"autonomy {name:15s} least {min(a):5.2f} h (start {a.index(min(a))}), most {max(a):5.2f} h; starts below 8 h: {[h for h in range(24) if a[h] < 8]}")
        rows.append(a)
    table("autonomy", ["h", "two", "low", "one", "double"], [[h, *(r[h] for r in rows)] for h in range(24)])
    w8, at8 = T.true_worst(P["use"], q, 8)
    out.append(f"8 h outage: {w8:.2f} m3 missing (start {at8}); nominal {math.ceil(w8 / .85)} m3; residence {math.ceil(w8 / .85) * .85 / P['day'] * 24:.1f} h")
    x = T.deficits(P["use"], q)
    for st in (6, 10, 16):
        miss = x[st - 1] + sum(P["use"][(st + k) % 24] for k in range(4))
        out.append(f"after an outage {st}-{st + 4}: missing {miss:.2f}; refill with one train {T.refill(P['use'], q, miss, st + 4):.1f} h, two {T.refill(P['use'], 2 * q, miss, st + 4):.1f} h")
    rows, miss = [[12, 8.5 - x[11], 8.5 - x[11]]], x[11]
    for h in range(12, 30):
        miss = max(0.0, miss + P["use"][h % 24] - (0 if 16 <= h < 20 else q))
        rows.append([h + 1, 8.5 - x[h % 24], 8.5 - miss])
    table("outage", ["h", "normal", "outage"], rows)
    night = P["use"][2]
    out.append(f"night: band 0.5 m3 lasts {0.5 / night:.1f} h, filled in {0.5 / (q - night) * 60:.0f} min")
    out.append(f"night starts without a band: train {q} against use {night:.4f}: runs {night / q * 60:.1f} min per hour")
    write_output(__file__, "b_tank", out)


def low():
    hol = (0.2 * d("units_design_day") * d("final_rinse_per_unit") / 1000 + d("manual_rinse_water"), 0.2 * sum(P["makeup"]),
           24 * 0.25 * d("second_pass_permeate_flow") * (1 / d("second_pass_recovery") - 1))
    day = sum(hol) * 1.03
    mean = P["day"] * d("mean_to_design_day_ratio")
    out = [f"holiday: rinse {hol[0]:.3f}, generator {hol[1]:.3f}, concentrate {hol[2]:.3f}; with losses {day:.3f} m3/d",
           f"residence holiday {8.5 / day * 24:.1f} h; mean day {mean:.2f} m3/d, {8.5 / mean * 24:.1f} h",
           f"water kept for 24 h on the holiday: {day:.2f} m3"]
    g24, g12 = W.rate(24), W.rate(12)
    out.append(f"g: 24 h {g24:.4f}, 12 h {g12:.4f}; 1/g {1 / g24:.1f} {1 / g12:.1f} h")
    sur = sum(P["surplus"])
    hol_sur = 24 * 0.25 * d("second_pass_permeate_flow")
    back = {"design day": sur, "mean day": sur * d("mean_to_design_day_ratio"), "14 m3": sur, "20 m3": sur, "holiday": hol_sur}
    out.append(f"surplus of the second pass: design day {sur:.2f} m3 ({d('second_pass_permeate_flow') * sum(d('second_pass_run_profile')):.2f} - {sum(P['dialysis']):.2f}), holiday {hol_sur:.2f} m3")
    for name, tau in (("design day", P["residence"]), ("mean day", 8.5 / mean * 24), ("14 m3", 14 * .85 / P["day"] * 24), ("20 m3", 2 * P["residence"]), ("holiday", 8.5 / day * 24)):
        v = {"20 m3": 17.0, "14 m3": 11.9}.get(name, 8.5)
        k = d("rinse_loop_return_flow") / v * 0.99
        k2 = W.return_rate(back[name] / 24, v)
        f = lambda g, kill=0.0: W.steady_count(1, 0, tau, g, kill)                                     # noqa: E731
        show = lambda v: "  grows" if v is None else f"{v:7.2f}"                                       # noqa: E731
        out.append(f"{name:11s} tau {tau:5.1f} h  k2 {k2:.4f} lamp {k:.4f}  24 h: {show(f(g24))} with return {show(f(g24, k2))}  12 h: {show(f(g12))} with return {show(f(g12, k2))} (10 % passes {show(f(g12, .9 * k2))})  lamp, 12 h {show(f(g12, k))}  older than 24 h {math.exp(-24 / tau):.3f}")
    out.append(f"turnover {1 / P['residence']:.4f} 1/h; whole nominal volume as water: {10 / P['day'] * 24:.1f} h")
    for g, n in ((g24, 24), (g12, 12)):
        for passed in (1.0, 0.0):
            c = T.followed(P, 1.0, growth=g, passed=passed)
            out.append(f"by the hour, doubling {n} h, return carries {passed:.0f} of the count: {min(c):.2f} (h {c.index(min(c))}) to {max(c):.2f} (h {c.index(max(c))})")
    ratio = sur / P["day"]
    out.append(f"surplus / use of the day: {ratio:.3f}; k2 tau has this value for every volume; no steady state from tau = {(1 + ratio) / g12:.1f} h (12 h), {(1 + ratio) / g24:.1f} h (24 h)")
    out.append(f"holiday with 24 h of water, 12 h: g tau {24 * g12:.2f}, with return {1 / (1 + hol_sur / day - 24 * g12):.2f}")
    rows = []
    for i in range(0, 61):
        tau = 0.5 * i + 0.01
        v = [W.steady_count(1, 0, tau, g24), W.steady_count(1, 0, tau, g12), W.steady_count(1, 0, tau, g12, ratio / tau)]
        rows.append([tau, *(a if a and a < 12 else "nan" for a in v)])
    table("growth", ["tau", "slow", "fast", "back"], rows)
    write_output(__file__, "c_age", out)


def loop():
    lo = L.loop()
    out = [f"{k:7s} {v:.5g}" for k, v in lo.items()]
    for dia in L.TUBES[:4]:
        back = 0.6 * math.pi / 4 * (dia / 1000) ** 2 * 3600
        out.append(f"tube {dia:5.1f}: return {back:.3f}, supply {back + 2:.3f}, velocity {(back + 2) / 3600 / (math.pi / 4 * (dia / 1000) ** 2):.2f}, drop {L.line(back + 2, dia, 120, 15)[3]:.0f} kPa")
    rho, mu = water(15)[:2]
    out.append(f"water 15 C: rho {rho:.1f}, mu {mu:.4e}; Re = 4000 at {4000 * mu / rho / 0.0348:.3f} m/s")
    u, re, f, dp, tau = L.line(lo["back"], 34.8, 60, 15)
    out.append(f"return: Re {re:.0f}, f {f:.4f}, drop on 60 m {dp:.2f} kPa, shear {tau:.3f} Pa, layer 5 nu/u* {5 * mu / rho / math.sqrt(tau / rho) * 1e6:.0f} um")
    g = L.line(0.25 * 3600 * math.pi / 4 * 0.0303 ** 2, 30.3, 1, 20)
    out.append(f"tube of 30.3 mm at 0.25 m/s, 20 C: Re {g[1]:.0f}, f {g[2]:.4f}, shear {g[4]:.3f} Pa; ours is {tau / g[4]:.1f} and {tau / 0.07:.0f} times (0.07 Pa: value of the paper)")
    out.append(f"valve at 80 C, Herat: (P1 - Psat) / (P1 - P2) = {(d('atmospheric_pressure') + 191.8 - p_sat(80)) / 191.8:.2f}")
    out.append(f"loop water replaced in {lo['volume'] / lo['back'] / 1000 * 3600:.0f} s (no draw)")
    for s in L.states():
        out.append(f"{s['name']:11s} supply {s['supply']:.3f} u {s['us']:.2f}/{s['ur']:.2f} drop {s['dps']:.1f}/{s['dpr']:.1f} head {s['head']:.2f} valve {s['valve']:.1f} Kv {s['kv']:.2f} speed {s['speed']:.3f} hydr {s['hydraulic'] * 1000:.0f} W")
    q, u, user = L.fixed_speed()
    hf = L.Pump(duty=(lo["supply"], lo["head"])).head(q)
    out.append(f"fixed speed, no draw: {q:.2f} m3/h, {u:.2f} m/s, head {hf:.2f} m, hydraulic {q / 3600 * 998 * L.G * hf:.0f} W, users {user:.0f} kPa, a = {L.Pump(duty=(lo['supply'], lo['head'])).a:.4f}")
    out.append(f"margin of the design head {lo['head'] - L.states()[0]['head']:.2f} m; real roughness no change")
    out.append(f"valve loss {lo['back'] / 3600 * L.states()[2]['valve'] * 1000:.0f} W; pump heats the day's water by {lo['power'] * 86400 / (P['day'] * 998 * 4.19):.2f} K")
    for site, pa in (("Herat", d("atmospheric_pressure")), ("Kabul", d("atmospheric_pressure_kabul"))):
        for t in (26, 80):
            out.append(f"NPSHA {site} {t} C: {L.npsha(pa, p_sat(t), water(t)[0], 0.3, 0.5):.2f} m  (Patm {pa}, Psat {p_sat(t):.2f}, rho {water(t)[0]:.1f})")
    rows = []
    for x in range(0, 121, 10):
        r = [x]
        for s in L.states()[::2]:
            r.append(200 + s["dps"] * (1 - x / 60) if x <= 60 else 200 - s["dpr"] * (x - 60) / 60)
        rows.append(r)
    table("pressure", ["x", "peak", "none"], rows)
    write_output(__file__, "d_loop", out)


def heat():
    t0, t1 = 15.0, 80.0
    vol = d("rinse_loop_volume") / 1000
    ro = 0.01905
    steel = L.steel_mass(120)
    cw = (liquid(300, t1).h - liquid(300, t0).h) / (t1 - t0)
    mass = vol / liquid(300, t0).v
    cap = mass * cw + steel * d("steel_heat_capacity")
    ua = L.insulated_loss(ro, ro + 0.02, d("insulation_conductivity"), d("outside_film_coefficient")) * 120
    bare = 10 * 2 * math.pi * ro * 120
    out = [f"loop: water {mass:.1f} kg, cw {cw:.3f}, steel {steel:.0f} kg, capacity {cap:.0f} kJ/K, heat {cap * 65 / 1000:.1f} MJ = {cap * 65 / 3600:.1f} kWh",
           f"loss at 80 C: insulated {ua:.1f} W/K, {ua * 58 / 1000:.2f} kW; bare {bare * 58 / 1000:.2f} kW"]
    for p in (6, 12):
        out.append(f"heater {p} kW: {L.warm_up(p * 1000, cap * 1000, ua, t0, t1, 22) / 60:.0f} min; without loss {cap * 65 / p / 60:.0f} min")
    big = 8.5 / liquid(100, t0).v
    out.append(f"tank: {big * cw * 65 / 3.6e6 * 1000:.0f} kWh = {big * cw / cap:.0f} times the loop")
    out.append(f"expansion: water leaves {mass * (liquid(300, t1).v - liquid(300, t0).v) * 1000:.2f} L; 60 m of tube grows {constant('thermal_expansion_austenitic_steel') * 60 * 65 * 1000:.0f} mm")
    out += [f"600 s at 80 C equals {W.minutes_at(t):8.1f} min at {t} C" for t in (90, 80, 75, 70, 65, 60)]
    write_output(__file__, "e_heat", out)


def branch():
    b = W.Branch(0.0475, 0.0015)
    out = [f"rig: conductance {b.conduct:.3e} W m/K, side {b.lateral:.3f} W/(m K), 1/m {1000 / b.m:.1f} mm, cap {b.cap:.4f} W/K"]
    rows = []
    for n in (6, 4):
        for u, x in W.PENETRATION[n].items():
            s = (n - x) * 0.05
            v = [21 + 57 * z for z in (b.end_ratio(s), b.with_cap(s), b.transient(s, 166, 60))]
            out.append(f"{n}d u {u:.2f} stirred {x} still {s * 1000:4.0f} mm mL {b.m * s:.2f} measured {W.MEASURED[n][u]:.1f}  fin {v[0]:.1f}  cap {v[1]:.1f}  166 min {v[2]:.1f}")
            rows.append([n, u, W.MEASURED[n][u], v[1]])
    for n in (6, 4, 2):
        table(f"austen{n}", ["u", "t"], [[u, t] for u, t in W.MEASURED[n].items()])
    h = W.Branch(0.0348, 0.00165)
    out.append(f"our tube 34.8: 1/m {1000 / h.m:.0f} mm")
    for s in (0, 1, 2, 3, 4):
        r = h.with_cap(s * 0.0381)
        t = 22 + 58 * r
        out.append(f"still length {s} d: end {t:.1f} C, time {W.minutes_at(t):.0f} min")
    out.append(f"loop 78, end 74.21: {10 ** ((78 - 74.21) / 10):.1f} times longer; end 34.35: {10 ** ((78 - 34.35) / 10):.0f} times")
    table("fin", ["n", "bare", "insulated"], [[k / 10, 22 + 58 * h.with_cap(k / 10 * 0.0381), 22 + 58 * W.Branch(0.0348, 0.00165, h_out=2.0).with_cap(k / 10 * 0.0381)] for k in range(0, 61)])
    write_output(__file__, "f_branch", out)


def quality():
    s, w = d("first_pass_permeate_tds"), d("first_pass_permeate_tds_winter")
    na, na_h = (58.44, 126.4), (84.01, 94.6)
    out = [f"{name} {c:.2f} mg/L: NaCl {W.conductivity(c, *na):.1f}, NaHCO3 {W.conductivity(c, *na_h):.1f} uS/cm" for name, c in (("summer", s), ("winter", w))]
    p2 = d("second_pass_permeate_tds") / s
    ks = W.return_rate(sum(P["surplus"]) / 24, P["usable"], p2)
    out.append(f"surplus {sum(P['surplus']):.2f} m3/d, passes {p2:.4f}, rate {ks:.4f} 1/h, k tau {ks * P['residence']:.3f}, time constant {1 / (ks + 1 / P['residence']):.2f} h")
    for name, c in (("summer", s), ("winter", w)):
        m = W.salt_steady(c, P["residence"], ks)
        hh = T.followed(P, c, passed=p2)
        peak = max(hh)
        out.append(f"tank {name}: mean balance {m:.2f} mg/L; by the hour {min(hh[7:23]):.2f} to {max(hh[7:23]):.2f} in 7-23 h, day {min(hh):.2f} to {peak:.2f} (h {hh.index(peak)}); at 12 h {hh[11]:.2f}")
        for q in (m, min(hh[7:23]), max(hh[7:23])):
            out.append(f"   {q:.2f} mg/L: NaCl {W.conductivity(q, *na):.1f}, NaHCO3 {W.conductivity(q, *na_h):.1f} uS/cm, chloride if NaCl {q * 35.45 / 58.44:.1f} mg/L")
        if name == "summer":
            table("salt", ["h", "c"], [[h + 0.5, z] for h, z in enumerate(hh)])
            worst = max(hh[7:23])
    for k in (1, 4, 10, 24):
        out.append(f"step, tank after {k} h with the return: {W.salt_step(k, P['residence'], ks):.3f}")
    idle = sum(P["makeup"]) + sum(P["rinse"])
    ti = P["usable"] / (idle * 1.03) * 24
    c0 = W.salt_steady(s, P["residence"], ks)
    out.append(f"second pass stands still: use {idle * 1.03:.2f} m3/d, tau {ti:.1f} h, from {c0:.1f} mg/L to {s - (s - c0) * math.exp(-24 / ti):.1f} after 24 h, {s - (s - c0) * math.exp(-72 / ti):.1f} after 72 h")
    out.append(f"step, final share: {1 / (1 + ks * P['residence']):.3f}")
    lim = 30 / na[1] * na[0]
    y = 1 - W.blend(worst, d("second_pass_permeate_tds"), lim)
    for _ in range(3):          # water taken from the second pass no longer comes back to the tank
        dr = [y * r for r in P["rinse"]]
        worst2 = max(T.followed(P, s, passed=p2, draw2=dr)[7:23])
        y2, y = y, 1 - W.blend(worst2, d("second_pass_permeate_tds"), lim)
    out.append(f"share of second-pass water in the rinse for 30 uS/cm: {1 - W.blend(worst, d('second_pass_permeate_tds'), lim):.3f}; with the smaller return {y:.3f} (tank {worst2:.2f} mg/L), {y * 2:.2f} m3/h at the peak draw, spare {d('second_pass_permeate_flow') - .72:.2f}; per day {y * d('rinse_water_design_day'):.2f} m3")
    x = W.blend(s, d("second_pass_permeate_tds"), lim)
    out.append(f"30 uS/cm as NaCl: {lim:.2f} mg/L; blend: first pass {x:.3f}, second pass {1 - x:.3f}; of {d('rinse_water_design_day'):.2f} m3/d: {(1 - x) * d('rinse_water_design_day'):.2f}")
    co2 = d("raw_carbon_dioxide") / 44.01e3
    ka = 10 ** -6.35
    hp = (-ka + math.sqrt(ka * ka + 4 * ka * co2)) / 2
    out.append(f"CO2 {co2 * 1e3:.3f} mmol/L: H+ {hp:.2e}, pH {-math.log10(hp):.2f}, {hp * 1000 * 394.3:.1f} uS/cm")
    tau = P["residence"]
    for t in (1, 4, 10, 24):
        out.append(f"step at the RO outlet, tank after {t} h: {1 - math.exp(-t / tau):.3f}")
    out.append(f"no colony: 100 mL {W.zero_limit(100):.2f}, 200 mL {W.zero_limit(200):.2f}, 10 mL {W.zero_limit(10):.1f} per 100 mL")
    for n in (12, 26, 52):
        out.append(f"fault in 10 % of the time, {n} samples: missed {W.missed(0.1, n):.4f}")
    write_output(__file__, "g_quality", out)


def examples():
    use = [0.1] * 6 + [1.0] * 6 + [0.6] * 6 + [0.2] * 6
    x = T.deficits(use, 0.5)
    b, r = max(x), T.reserve(use, 3)
    v = T.nominal(b, r, .85)
    out = [f"clinic: day {sum(use):.1f}, balance {b:.2f}, reserve {r:.2f}, /0.85 {(b + r) / .85:.2f}, nominal {v}, residence {v * .85 / sum(use) * 24:.1f} h, worst {T.true_worst(use, .5, 3)}"]
    tau = 8.5 / 1.2
    out.append(f"leak: tau {tau:.3f} h, factor {1 - math.exp(-1 / tau):.4f}, rise {72 * (1 - math.exp(-1 / tau)):.2f}; time for 2 mg/L {-tau * math.log(1 - 2 / 72) * 60:.1f} min")
    s, p2 = d("first_pass_permeate_tds"), d("second_pass_permeate_tds") / d("first_pass_permeate_tds")
    ks = W.return_rate(P["surplus"][12], 8.5, p2)
    fast = 1 / (1 / tau + ks)
    out.append(f"leak with the return: k {ks:.4f} 1/h, time constant {fast:.3f} h, plateau {72 * fast / tau:.2f}, rise {72 * W.salt_step(1, tau, ks):.2f}; time for 2 mg/L {-fast * math.log(1 - 2 / (72 * fast / tau)) * 60:.1f} min; missing at 12 h {P['deficit'][11]:.3f} m3, start {T.followed(P, s, passed=p2)[11]:.1f} mg/L")
    dia, back, sup = L.choose(1.0, 0.6)
    u, re, f, dp, _ = L.line(sup, dia, 80, 15)
    h = L.head(dp + 150)
    out.append(f"small loop: {dia} mm, return {back:.3f}, supply {sup:.3f}, u {u:.2f}, Re {re:.0f}, f {f:.4f}, drop {dp:.1f}, head {h:.1f} m, power {sup / 3600 * 998 * L.G * h / .45:.0f} W")
    # exercises
    tr = 1.4
    y = T.deficits(P["use"], tr)
    out.append(f"train 1.4: balance {max(y):.3f}, nominal {T.nominal(max(y), P['reserve'], .85)}")
    out.append(f"6 h reserve: {T.reserve(P['use'], 6):.3f}, nominal {T.nominal(P['balance'], T.reserve(P['use'], 6), .85)}")
    for share, name in ((0.5, "each half"), (0.7, "70 %"), (0.3, "30 %")):
        t = P["residence"] * 0.5 / share
        out.append(f"tank with {name} of the flow: tau {t:.2f}, ratio {W.steady_count(1, 0, t, W.rate(24)):.3f}")
    n1, n2 = (W.steady_count(1, 0, P["residence"] * .5 / s, W.rate(24)) for s in (0.7, 0.3))
    out.append(f"mixture 70/30: {0.7 * n1 + 0.3 * n2:.3f}")
    s2 = (1 / (1 - W.rate(24) * P["residence"] / 2)) ** 2
    out.append(f"series of two halves: {s2:.3f}; one mixed: {W.steady_count(1, 0, P['residence'], W.rate(24)):.3f}")
    out.append(f"valve half: Kv at 2.05 m3/h and 100 kPa {2.0545:.2f}")
    a, c = L.line(2.0545, 34.8, 60, 15), L.line(2.0545, 34.8, 60, 80)
    out.append(f"80 C: Re {c[1]:.0f} against {a[1]:.0f}; drop {c[3]:.2f} against {a[3]:.2f} kPa")
    for site in ("", "_low", "_high"):
        out.append(f"project tank{site}: {d('permeate_tank_volume' + site)} m3, day {d('permeate_design_day' + site)}, residence {d('permeate_tank_volume' + site) * .85 / d('permeate_design_day' + site) * 24:.1f} h")
    conc = d("second_pass_permeate_flow") * (1 / .75 - 1) * sum(d("second_pass_run_profile"))
    day = P["day"] + 1.03 * (conc - d("second_pass_concentrate_design_day"))
    out.append(f"recovery 0.75: concentrate {conc:.2f} m3/d, use {day:.2f}, running {day / P['q1']:.1f} h")
    b = W.Branch(0.0348, 0.00165)
    xp = 4.2 * 0.0348
    out.append(f"branch of 250 mm: stirred {xp * 1000:.0f}, still {250 - xp * 1000:.0f} mm, end without cap loss {21 + 57 * b.end_ratio(.25 - xp):.1f} C, with {21 + 57 * b.with_cap(.25 - xp):.1f} C; 200 mm: {21 + 57 * b.end_ratio(.2 - xp):.1f} / {21 + 57 * b.with_cap(.2 - xp):.1f} C")
    r = b.end_ratio(0.06)
    out.append(f"still 60 mm: mL {b.m * .06:.2f}, ratio {r:.3f}, end {22 + 58 * r:.1f} C, {W.minutes_at(22 + 58 * r):.0f} min; still 100 mm ratio {b.end_ratio(.1):.3f}")
    out.append(f"insulated branch 1/m {1000 / W.Branch(0.0348, 0.00165, h_out=2.0).m:.0f} mm; conductance {b.conduct:.3e}")
    for n in (1, 2):
        at = 1 if n == 1 else 3
        t = T.refill(P["use"], n * P["q1"], 5.4, at)
        out.append(f"refill 5.4 m3 at night with {n} unit(s): {5.4 / (n * 1.2 - .07):.2f} h; hourly balance, start {at} h: {t:.2f} h")
    out.append(f"missed, 5 %, 52: {W.missed(.05, 52):.4f}; 14 m3: {14 * .85 / P['day'] * 24:.1f} h; 13 m3: {13 * .85 / P['day'] * 24:.1f} h; water 80 C mu {water(80)[1]:.3e}, f {c[2]:.4f}")
    write_output(__file__, "h_examples", out)


def revised():
    """The revised design beside the first one: the second pass runs all night, the generators take more make-up."""
    r = lambda k: bookdata.read("revised_water", k)                                                 # noqa: E731
    q, days = P["q1"], T.revised_days(r("permeate_design_day"), r("second_pass_run_hours"))
    out = []
    for name, use in (("first design", P["use"]), ("second pass all night", days["night"]), ("whole revised day", days["whole"])):
        x = T.deficits(use, q)
        b, s = max(x), T.reserve(use, 4)
        a, one = (min(T.autonomy(use, q, v, h) for h in range(24)) for v in (8.5, 4.25))
        miss = x[9] + sum(use[10:14])
        out += [f"{name}: day {sum(use):.2f} m3, night {use[2]:.3f} m3/h, balancing {b:.2f}, reserve {s:.2f}, sum / 0.85 = {(b + s) / .85:.2f}",
                f"   least autonomy {a:.2f} h, one tank {one:.2f} h; after an outage 10-14: one train {T.refill(use, q, miss, 14):.1f} h, two {T.refill(use, 2 * q, miss, 14):.1f} h; band 0.5 m3 lasts {0.5 / use[2]:.1f} h"]
    conc = 24 * d("second_pass_permeate_flow") * (1 / d("second_pass_recovery") - 1)
    hol = 1.03 * (0.2 * d("units_design_day") * d("final_rinse_per_unit") / 1000 + d("manual_rinse_water") + 0.2 * sum(P["makeup"]) + conc)
    out.append(f"holiday, second pass all day: concentrate {conc:.2f}, use {hol:.2f} m3, residence {8.5 / hol * 24:.1f} h")
    both = 2 * q / d("first_pass_recovery")
    out.append(f"both trains on one carbon line: feed {both:.2f} m3/h, contact {r('carbon_volume_total') / 1000 / both * 60:.1f} min in {r('carbon_volume_total'):.0f} L")
    area = math.pi / 4 * 0.0221 ** 2 * 3600
    out.append(f"dialysis loop 22.1 mm: 0.83 m3/h {0.83 / area:.2f} m/s, 0.43 m3/h {0.43 / area:.2f} m/s")
    for co in (d("raw_carbon_dioxide"), r("raw_carbon_dioxide")):
        c, k = co / 44.01e3, 10 ** -6.35
        hp = (-k + math.sqrt(k * k + 4 * k * c)) / 2
        out.append(f"CO2 {co:.1f} mg/L, no bicarbonate: pH {-math.log10(hp):.2f}, {hp * 1000 * 394.3:.1f} uS/cm")
    write_output(__file__, "i_revised", out)


def hand():
    def rec(v, unit, note, tag="computed", source="companion/ch30"):
        return dict(value=v, unit=unit, note=note, tag=tag, source=source, retrieved="2026-12-25")
    a = [T.autonomy(P["use"], P["q1"], 8.5, h) for h in range(24)]
    one = [T.autonomy(P["use"], P["q1"], 4.25, h) for h in range(24)]
    publish("ch30", {
        "tank_least_autonomy": rec(round(min(a), 3), "h", "shortest time from loss of all RO production to an empty tank, both tanks in use, design day"),
        "tank_least_autonomy_one_tank": rec(round(min(one), 3), "h", "the same with one tank out of service"),
        "tank_autonomy_profile": rec([round(x, 3) for x in a], "h", "the same for an outage that starts at full hour 0..23"),
        "tank_start_band": rec(0.5, "m3", "level drop below full at which the RO train starts", "assumed", "chosen in chapter 30, inside the margin of the tank"),
        "rinse_conductivity_summer_as_nacl": rec(round(W.conductivity(d("first_pass_permeate_tds"), 58.44, 126.4), 2), "uS/cm", "water at the OUTLET of the first pass, summer, if all salt were NaCl, 25 C; the tank is weaker, see rinse_tank_tds_peak"),
        "rinse_tank_tds_peak": rec(round(max(T.followed(P, d("first_pass_permeate_tds"), passed=d("second_pass_permeate_tds") / d("first_pass_permeate_tds"))[7:23]), 2), "mg/L", "salt of the tank water in the rinsing hours, highest hourly mean, summer, second pass running and its surplus returned"),
        "dead_leg_limit": rec(2, "d", "longest branch without flow, from the axis of the loop, in branch diameters", "assumed", "chosen in chapter 30 from the measurements of Austen 2005 at loop velocities near 0.6 m/s"),
    })


if __name__ == "__main__":
    demand(); tank(); low(); loop(); heat(); branch(); quality(); examples(); revised(); hand()      # noqa: E702
