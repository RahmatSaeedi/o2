"""Chapter 28: what happens if the arrangement, the age, the salt or the model is changed.

    python companion/ch28/ch28_checks.py
"""
from __future__ import annotations

import csv
import math
import os
import sys

import ch28_model as M
from ch28_model import D
from ch28_sizing import DATA, feed_mix, langelier, needs, project, softened, solubility, wrap
from bookdata import constant, read, write_output

HOURS2 = 17 + 7 / 4        # h/d of the second pass (lesson a)
NACL_PI = 2 * .95 * constant("gas_constant") * 298.15 / M.NACL / 1e6      # MPa per mg/L, all salt as NaCl


def out(name, rows):
    write_output(__file__, name, [y for x in rows for y in wrap(x)])


def least_recycle(array, goal=0.70, **kw):
    """Smallest recycle that keeps every element at or above the least concentrate flow."""
    def f(r):
        return project(array=array, recycle=r, **kw)["least"] - goal
    return M.root(f, 0.3, 0.02, 0.0, 3.0, 1e-6)


def show(name, r):
    return (f"{name}: recycle {r['recycle']:.3f} pump {r['q']:.3f} p {r['p']:.4f} drop {1000 * r['drop']:.0f} kPa"
            f" least {r['least']:.3f} ymax {r['ymax']:.4f} cf {r['c']:.0f} cp {r['cp']:.2f} q*p {r['q'] * r['p'] / 3.6:.4f} kW")


def salt_b(t):
    """Salt permeability against 25 C, constant of chapter 13 (An et al. 2023)."""
    k = read("ch13", "salt_permeability_temperature_constant")
    return math.exp(k * (1 / 298.15 - 1 / (t + 273.15)))


def permeate_ph(hco3, co2):
    """pH from the first constant of carbonic acid; hco3 and co2 in mg/L."""
    return 6.35 + math.log10((hco3 / 61.017) / (co2 / 44.01))


def arrays():
    rows = []
    for season in ("winter", "summer"):
        rows += [season, show("2:1, project", project(season=season)),
                 show("2:1, no recycle", project(season=season, recycle=0.0)),
                 show("2:1, all above 0.70", project(season=season, recycle=least_recycle((2, 1), season=season))),
                 show("1:1:1, same recycle", project(season=season, array=(1, 1, 1)))]
    out("a_arrays", rows)
    for name, arr in (("two", (2, 1)), ("line", (1, 1, 1))):
        with open(os.path.join(DATA, f"ch28-flow-{name}.csv"), "w", newline="\n") as fh:
            c = csv.writer(fh, lineterminator="\n")
            c.writerow(["n", "qc", "y"])
            for i, (_, e) in enumerate(project(array=arr)["run"], 1):
                c.writerow([i, f"{e['qc']:.4f}", f"{100 * e['y']:.2f}"])


def held(p, t, waste=None, recycle=None, **kw):
    """The train at a HELD feed pressure; the drain and recycle flows stay as in the design (valves untouched).

    The pump is assumed to give whatever flow is asked at this pressure.
    """
    waste, recycle = waste or D("first_pass_concentrate_flow"), recycle or D("first_pass_recycle_flow")
    salt, c = feed_mix()[1], feed_mix()[1]

    def run(qp, c):
        for _ in range(100):
            q = qp + waste + recycle
            r = M.totals(M.train(q, c, p, t, **kw))
            new = ((qp + waste) * salt + recycle * r["cc"]) / q
            if abs(new - c) < 1e-6:
                break
            c = new
        return dict(r, q=q)
    lo, hi = 0.1, 6.0
    while hi - lo > 1e-6:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if run(mid, c)["qp"] > mid else (lo, mid)
    r = run(lo, c)
    return dict(r, Y=lo / (lo + waste))


def tank(season, passage=0.03):
    """Salt balance of the permeate tank closed over the day, with the surplus of the second pass coming back.

    passage: permeate salt of the second pass over its fresh feed (chapter 31: 0.02 to 0.054; it hardly matters).
    """
    day, y2 = D("permeate_design_day"), D("second_pass_recovery")
    back = D("second_pass_concentrate_design_day")
    made = back * y2 / (1 - y2)
    surplus = made - D("dialysis_water_design_day")
    share = back / (day / D("first_pass_recovery"))
    c2 = D("second_pass_concentrate_tds")
    for _ in range(100):
        fresh = (1 - share) * D("softened_tds") + share * c2
        r = M.operate(D("first_pass_permeate_flow"), D("first_pass_recovery"), fresh, D(f"raw_water_temperature_{season}"))
        inside = day * r["cp"] / (day + surplus * (1 - passage))
        new = inside * (1 - y2 * passage) / (1 - y2)
        if abs(new - c2) < 1e-6:
            break
        c2 = new
    return dict(r, tank=inside, c2=c2, fresh_salt=fresh, back=back, made=made, surplus=surplus)


def closed_tank():
    day = D("permeate_design_day")
    c1, y2 = D("first_pass_permeate_tds"), D("second_pass_recovery")
    rows = [f"project value: ({c1:.1f} - {y2} x {D('second_pass_permeate_tds'):.2f}) / {1 - y2:.2f} = "
            f"{(c1 - y2 * D('second_pass_permeate_tds')) / (1 - y2):.1f} mg/L"]
    for season in ("winter", "summer"):
        r, base = tank(season), project(season=season)
        rows += [f"{season}: second pass makes {r['made']:.2f} m3/d, surplus {r['surplus']:.2f}; into the tank {day + r['surplus']:.2f} m3/d",
                 f"  limit if all salt left with the concentrate: {day * base['cp'] / r['back']:.0f} mg/L;"
                 f" by hand {day * base['cp'] / (day + r['surplus']) / (1 - y2):.1f}",
                 f"  closed balance: tank {r['tank']:.1f}, concentrate of pass 2 {r['c2']:.1f} mg/L = {r['c2'] * r['back'] / 1000:.3f} kg/d;"
                 f" fresh feed {r['fresh_salt']:.1f}, drain {r['cc']:.0f}, permeate {r['cp']:.2f} mg/L,"
                 f" p {r['p']:.4f} MPa ({1000 * (r['p'] - base['p']):+.1f} kPa)"]
        rows += [f"  salt passage {x}: concentrate of pass 2 {tank(season, x)['c2']:.1f}" for x in (.02, .054)]
    real = D("second_pass_concentrate_design_day") / HOURS2
    idle = HOURS2 - D("first_pass_run_hours_design_day")
    rows.append(f"second pass concentrate {real:.4f} m3/h for {HOURS2} h; {idle:.2f} h longer than the first pass:"
                f" {real * idle:.2f} m3")
    fresh = D("first_pass_feed_flow")
    v = D("carbon_volume_total") / 1000
    rows.append(f"carbon: second pass off {60 * v / fresh:.1f} min, on {60 * v / (fresh - real):.1f} min at {fresh - real:.2f} m3/h")
    out("j_tank", rows)


def growth():
    """Kabul with both arrays, twelve elements with both arrays, thirty stations, surface scale."""
    kr = M.root(lambda x: project("_kabul", recycle=x)["least"] - .7, .2, .02, 0, 3, 1e-6)
    rows = ["Kabul", show("2:1", project("_kabul")), show("2:1, all above 0.70", project("_kabul", recycle=kr)),
            show("1:1:1", project("_kabul", array=(1, 1, 1))), "12 elements, 1.7 m3/h, Herat, winter, aged"]
    fresh = feed_mix()[1]

    def twelve(**kw):
        return M.operate(1.7, .7, fresh, 10, each=4, **kw)
    x = M.root(lambda r: twelve(recycle=r)["least"] - .7, .15, .02, 0, 3, 1e-6)
    rows += [show("1:1:1", twelve(array=(1, 1, 1))), show("2:1", twelve()), show("2:1, all above 0.70", twelve(recycle=x))]
    use, day = needs()
    v2 = use["second_concentrate"]
    for v in (v2, v2 * 30 / 24):
        d = 1.03 * (use["generators"] + use["rinse"] + use["dialysis"] * 30 / 24 + v)
        rows.append(f"30 stations, second-pass concentrate {v:.2f}: day {d:.1f} m3, one train {d / 1.2:.1f} h")
    d = 1.03 * (use["generators"] + use["rinse"])
    rows.append(f"no dialysis: day {d:.2f} m3; permeate of today is {day / d:.1f} times that")
    rows.append(f"soft water per m3 really used: {(day / .7 - v2) / (day - v2 - use['losses']):.2f}")
    w = softened()
    for y in (.7, .75):
        for b in (1, M.beta(.15)):
            k = b / (1 - y)
            i = langelier(w["calcium"] * k, w["bicarbonate"] * k, D("softened_tds") * k, D("raw_ph") + math.log10(k))
            rows.append(f"Langelier index of softened concentrate, recovery {y}, factor at the wall {b:.3f}: {i:+.2f}")
    rows.append(f"line of nine at F_F 0.72: p {project(array=(1, 1, 1), age_a=.72)['p']:.3f}; 2:1: {project(age_a=.72)['p']:.3f} MPa")
    base = project()
    for z in (2.0, 3.0):
        r = project(age_b=z)
        rows.append(f"salt ageing {z}: winter p {1000 * (r['p'] - base['p']):+.1f} kPa")
    r = M.operate(1.2, .7, fresh, 26, pi=NACL_PI)
    rows.append(f"osmotic pressure as NaCl, summer: permeate {r['cp']:.2f} mg/L")
    out("k_growth", rows)


def season(base, summer):
    rows = [f"winter aged {base['p']:.4f} MPa, {base['cp']:.2f} mg/L; summer aged {summer['p']:.4f}, {summer['cp']:.2f}"]
    for s in ("winter", "summer"):
        n = project(season=s, age_a=1.0, age_b=1.0)
        rows.append(f"{s} new: {n['p']:.4f} MPa, {n['cp']:.2f} mg/L, last flux {n['last']:.2f}, first {n['first']:.2f}")
    for name, p, t, kw in (("winter pressure kept in summer, new membranes", base["p"], 26, dict(age_a=1.0, age_b=1.0)),
                           ("winter pressure kept in summer, aged", base["p"], 26, {}),
                           ("summer pressure kept in winter, aged", summer["p"], 10, {})):
        r = held(p, t, **kw)
        wall = 1.1 * D("raw_silica") / (1 - r["Y"])
        rows.append(f"{name}, drain valve untouched: permeate {r['qp']:.3f} m3/h, in 24 h {24 * r['qp']:.1f} m3, pump {r['q']:.2f},"
                    f" first flux {r['first']:.1f}, recovery {r['Y']:.3f}, silica at the wall {wall:.1f} mg/L, solubility {solubility(t):.1f}")
    for a in (1.0, .9, .8, .7, .6):
        r = project(age_a=a)
        rows.append(f"A_w factor {a:.1f}: winter pressure {r['p']:.4f} MPa ({100 * (r['p'] / base['p'] - 1):+.1f} %), permeate {r['cp']:.2f}")
    for b in (1.0, 1.5, 2.0, 3.0):
        r = project(season="summer", age_b=b)
        rows.append(f"B_s factor {b:.1f}: summer permeate {r['cp']:.2f} mg/L")
    out("b_season", rows)


def model(base, summer):
    fresh, rows = feed_mix()[1], []
    for s, t in (("winter", 10), ("summer", 26)):
        r = project(season=s, tcf_b=salt_b)
        rows.append(f"B_s with its own temperature factor, {s}: {salt_b(t):.4f} against {M.tcf(t):.4f};"
                    f" permeate {r['cp']:.2f} mg/L, p {r['p']:.4f}")
    pi = D("softened_osmotic_pressure") / D("softened_tds")
    r = M.operate(1.2, .7, fresh, 10, pi=pi * 283.15 / 298.15)
    rows.append(f"osmotic pressure at 10 C: p {r['p']:.4f} MPa ({1000 * (r['p'] - base['p']):+.1f} kPa)")
    r = M.operate(1.2, .7, fresh, 10, pi=NACL_PI)
    rows.append(f"osmotic pressure of all salt as NaCl ({NACL_PI * D('softened_tds'):.5f} for {D('softened_osmotic_pressure'):.5f} MPa):"
                f" p {r['p']:.4f} ({1000 * (r['p'] - base['p']):+.1f} kPa)")
    for k in (.008, .0138, .018):
        M.LOSS, old = k, M.LOSS
        r = project()
        M.LOSS = old
        rows.append(f"loss coefficient {k:.4f}: drop {1000 * r['drop']:.0f} kPa, p {r['p']:.4f} MPa ({1000 * (r['p'] - base['p']):+.1f} kPa)")
    v = 0.01 * (4.402868 * 37 / 7.2) ** 1.7 * 6.894757
    rows.append(f"8-inch rule scaled by area (37 / 7.2 m2): {v:.2f} kPa at 1 m3/h")
    for s, t in (("winter", 10), ("summer", 26)):
        r = project(season=s)
        g = M.fine(r["q"], r["c"], r["p"], t)
        rows.append(f"slices, {s}: permeate {g['qp']:.4f} m3/h, {g['cp']:.2f} mg/L, concentrate {g['cc']:.0f};"
                    f" elements {r['qp']:.4f}, {r['cp']:.2f}, {r['cc']:.0f}")
    out("c_model", rows)


def carbon_dioxide(summer):
    """CO2 passes; the ions of the permeate are taken in the proportion of the feed."""
    co2 = D("raw_carbon_dioxide")
    part = D("raw_bicarbonate") / D("softened_tds")
    hco3 = summer["cp"] * part
    rows = [f"CO2 {co2:.2f} mg/L = {co2 / 44.01:.4f} mmol/L; summer permeate {summer['cp']:.2f} mg/L",
            f"bicarbonate {hco3:.2f} mg/L = {hco3 / 61.017:.4f} mmol/L; permeate pH {permeate_ph(hco3, co2):.2f} (feed 7.6)"]
    c2 = D("second_pass_permeate_tds")
    b0, k1x = c2 * part / 61.017e3, 10 ** -6.35 * co2 / 44.01e3          # mol/L: H (b0 + H) = K1 [CO2]
    h = (-b0 + math.sqrt(b0 * b0 + 4 * k1x)) / 2
    rows.append(f"second pass: salt {c2:.2f} mg/L, bicarbonate {b0 * 1e6:.2f} umol/L; H {h * 1e6:.2f} umol/L, pH {-math.log10(h):.2f};"
                f" conductivity of H with its bicarbonate {h * 1e3 * (349.8 + 44.5):.2f} uS/cm")
    out("d_carbon_dioxide", rows)


def puzzle():
    fresh = feed_mix()[1]
    lsi = langelier(58 / .3, 305 / .3, 794.5 / .3, 7.6 + math.log10(1 / .3))
    day = D("permeate_design_day")
    n0 = day / D("membrane_test_flow")
    rows = [f"softener passed by: Langelier {lsi:.2f}", "what each step does to the number of elements",
            f"  data sheet, 24 h {n0:.2f}; 18 h {n0 * 24 / 18:.2f}; flux 20 instead of {M.SHEET['J']:.1f}"
            f" {day / 18 * 1000 / 20 / M.AREA:.2f}; train 1.2 {1.2e3 / 20 / M.AREA:.2f}; ratio of fluxes {M.SHEET['J'] / 20:.3f}",
            show("3 in line, winter aged", M.operate(1.2, .7, fresh, 10, array=(1,))),
            show("3 in line, winter new", M.operate(1.2, .7, fresh, 10, array=(1,), age_a=1.0, age_b=1.0)),
            show("3 in line, summer new", M.operate(1.2, .7, fresh, 26, array=(1,), age_a=1.0, age_b=1.0)),
            f"  mean flux {1.2e3 / 3 / 7.2:.1f}"]
    out("e_puzzle", rows)


def examples():
    fresh, rows = feed_mix()[1], []
    e = M.data_sheet(flow=9.1 * .85, rejection=.99)
    rows.append(f"weaker element (7.735 m3/d, 99.0 %): J {e['J']:.2f}, A {e['A']:.2f}, B {e['B']:.3f}")
    q = 3.0 / 10
    rows.append(f"clinic: {q:.2f} m3/h; area at 20 {q * 50:.1f} m2; elements {q * 50 / 7.2:.2f}")
    for Y in (.5, .6):
        rec = max(.7 - (q / Y - q), 0)
        rows.append(f"  Y {Y}: fresh {q / Y:.3f}, waste {q / Y - q:.3f}, recycle {rec:.3f}, pump {q / Y + rec:.3f}")
        for a, b in ((1, 1), (.8, 1.5)):
            r = M.operate(q, Y, 1000.0, 15, array=(1,), age_a=a, age_b=b, recycle=rec, pi=NACL_PI)
            rows.append(f"    15 C age {a}: p {r['p']:.4f}, suction {r['c']:.0f} mg/L, permeate {r['cp']:.2f}, conc {r['cc']:.0f},"
                        f" y max {r['ymax']:.4f}, J {r['first']:.2f} to {r['last']:.2f}, drop {1000 * r['drop']:.1f}")
    for t in (5, 12, 20):
        s = 10 ** (4.52 - 731 / (t + 273.15))
        rows.append(f"silica solubility at {t} C {s:.1f}; limit with 30 mg/L {1 - 1.1 * 30 / s:.3f}, with 18 {1 - 1.1 * 18 / s:.3f}")
    rows.append(f"TCF 5: {M.tcf(5):.4f}, 12: {M.tcf(12):.4f}, 18: {M.tcf(18):.4f}; chart 95 mg/L: limit {1 - 1.1 * 22 / 95:.3f}")
    for t in (10, 26):
        r = M.operate(1.2, .75, fresh, t)
        rows.append(f"recovery 0.75, {t} C: p {r['p']:.4f}, cp {r['cp']:.2f}, recycle {r['recycle']:.3f}, pump {r['q']:.3f}, cc {r['cc']:.0f}")
        r = M.operate(1.2, .7, D("softened_tds"), t)
        rows.append(f"no second-pass concentrate, {t} C: cp {r['cp']:.2f}, p {r['p']:.4f}")
    r = M.operate(1.7, .7, fresh, 10, each=4)
    rows.append(f"high demand, 12 elements: p {r['p']:.4f}, recycle {r['recycle']:.3f}, least {r['least']:.3f}, flux {1.7e3 / 86.4:.2f}")
    r = M.operate(1.7, .7, fresh, 10)
    rows.append(f"1.7 m3/h on 9 elements: flux {1.7e3 / 64.8:.1f}, p {r['p']:.4f}, least {r['least']:.3f}, ymax {r['ymax']:.3f}")
    out("f_examples", rows)


def revised(base):
    """The revised design beside the first one: silica by hand, contact time, gypsum in the drain."""
    sys.path.insert(0, os.path.join(os.path.dirname(M.HERE), "ch12"))
    import ch12_water as W
    rows, back = [], D("second_pass_permeate_flow") * (1 / .85 - 1)             # m3/h of second-pass concentrate
    for s, name, low, wells in (("", "Herat", 10, (.7, .65)), ("_kabul", "Kabul", 8, (.6, .55))):
        b, sol = read("revised_water", "silica_polarisation_factor" + s), solubility(low)
        for y, key in zip(wells, ("design", "first_winter")):
            share = back * y / 1.2
            bulk = D("raw_silica" + s) * (1 - share) / (1 - y)
            # The factor belongs to one flow past the last element; without recycle (Kabul) it falls when the recovery falls.
            ratio = read("revised_water", f"silica_wall_ratio_{key}{s}")
            rows.append(f"{name} recovery {y}: second-pass share {share:.3f}, silica of the drain {bulk:.1f}, settled ratio {ratio:.3f}"
                        f" = factor {ratio * sol / bulk:.2f}, wall silica {ratio * sol:.1f} of {sol:.1f}")
        y = D("first_pass_recovery" + s)
        rows.append(f"  second pass off at {y}: ratio {b * D('raw_silica' + s) / (1 - y) / sol:.2f}")
        qp = 1.0 if s else 1.2
        off = read("revised_water", "recovery_second_pass_off" + s)
        litres = read("revised_water", "carbon_volume_total")
        rows.append(f"  recovery {off} then: feed {qp / off:.2f} m3/h, carbon {litres:.0f} L: {60 * litres / 1000 * off / qp:.1f} min,"
                    f" two trains {30 * litres / 1000 * off / qp:.1f} min")
    last = base["run"][-1][1]
    rows.append(f"last element, winter: flux {last['j']:.1f}")
    w = softened()
    k = 1 / (1 - .7)
    names = dict(Ca="calcium", Mg="magnesium", Na="sodium", K="potassium", HCO3="bicarbonate", SO4="sulfate", Cl="chloride")
    mg = {i: w[n] * k for i, n in names.items()}
    si = W.full(mg, co2=D("raw_carbon_dioxide") / 44.01, t=10.0)[1]["gypsum"]
    rows.append(f"drain at recovery 0.7: Ca {mg['Ca']:.1f}, SO4 {mg['SO4']:.0f} mg/L; gypsum activity product / constant at 10 C {100 * 10 ** si:.2f} %")
    rows.append(f"  concentrations instead of activities {100 * mg['Ca'] / 40.08e3 * mg['SO4'] / 96.06e3 * 10 ** W.pk('gypsum', 10.0):.2f} %")
    out("l_revised", rows)


def main():
    base, summer = project(), project(season="summer")
    arrays()
    season(base, summer)
    model(base, summer)
    carbon_dioxide(summer)
    puzzle()
    examples()
    closed_tank()
    growth()
    revised(base)


if __name__ == "__main__":
    main()
