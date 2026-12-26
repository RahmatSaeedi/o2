"""Chapter 28: the RO plant of the project, from the water of a day to the feed pressure.

    python companion/ch28/ch28_sizing.py
"""
from __future__ import annotations

import csv
import math
import os

import ch28_model as M
from ch28_model import D
from bookdata import constant, write_output

DATA = os.path.join(M.HERE, "..", "..", "diagrams", "data")


def up(x, step):
    return round(math.ceil(x / step - 1e-9) * step, 6)


def needs():
    """Permeate of the design day, m3/d, use by use."""
    use = dict(generators=sum(D("makeup_hourly_profile")), rinse=D("rinse_water_design_day"),
               dialysis=D("dialysis_water_design_day"), second_concentrate=D("second_pass_concentrate_design_day"))
    total = sum(use.values())
    use["losses"] = D("permeate_loss_fraction") * total
    return use, total + use["losses"]


def solubility(t):
    """Amorphous silica, mg/L: 10^(4.52 - 731/T)."""
    return 10 ** (4.52 - 731 / (t + 273.15))


def silica_limit(site=""):
    si, t = D("raw_silica" + site), D("raw_water_temperature_winter" + site)
    return 1 - D("design_polarisation_factor") * si / solubility(t)


def down(x, step):
    return round(math.floor(x / step + 1e-9) * step, 6)


def langelier(ca, hco3, tds, ph, t=25.0):
    """Langelier index by the common short formula; ions and tds in mg/L."""
    a = (math.log10(tds) - 1) / 10
    b = -13.12 * math.log10(t + 273.15) + 34.55
    c = math.log10(2.497 * ca) - 0.4
    d = math.log10(hco3 * 50.04 / 61.017)
    return ph - (9.3 + a + b - c - d)


MOLAR = dict(calcium=40.078, magnesium=24.305, sodium=22.990, potassium=39.098, bicarbonate=61.017,
             sulfate=96.06, chloride=35.453, nitrate=62.004, fluoride=18.998)


def raw(site=""):
    def get(k):
        try:
            return D(f"raw_{k}{site}")
        except KeyError:                     # equal to Herat
            return D(f"raw_{k}")
    return {k: get(k) for k in MOLAR}


def softened(site=""):
    """Calcium and magnesium replaced by the same charge of sodium (5 mg/L CaCO3 left)."""
    w = raw(site)
    keep = D("softener_leakage") / (100.087 * (w["calcium"] / 40.078 + w["magnesium"] / 24.305))
    out = dict(w, calcium=w["calcium"] * keep, magnesium=w["magnesium"] * keep)
    out["sodium"] += 2 * (1 - keep) * (w["calcium"] / 40.078 + w["magnesium"] / 24.305) * 22.990
    return out


def osmotic(water, silica, t=25.0):
    """phi R T sum c, MPa."""
    mol = sum(water[k] / MOLAR[k] for k in MOLAR) + silica / 60.084
    return D("osmotic_coefficient") * constant("gas_constant") * (t + 273.15) * mol / 1e6


def feed_mix(site="", permeate_day=None):
    """Mean salt of the fresh feed: softened water with the second-pass concentrate."""
    day, y = D("permeate_design_day"), D("first_pass_recovery" + site)
    try:
        tds, back = D("softened_tds" + site), D("second_pass_concentrate_tds" + site)
    except KeyError:
        tds, back = D("softened_tds"), D("second_pass_concentrate_tds")
    share = D("second_pass_concentrate_design_day") / (day / y)
    return share, (1 - share) * tds + share * back


def project(site="", season="winter", **kw):
    """The design point of the project in one season."""
    pi = D("softened_osmotic_pressure" + site) / D("softened_tds" + site)
    return M.operate(D("first_pass_permeate_flow"), D("first_pass_recovery" + site), feed_mix(site)[1],
                     D(f"raw_water_temperature_{season}{site}"), pi=pi, **kw)


def table(r):
    out = ["pos    q     c    p     J     y    beta   cp    qc    cc   drop(kPa)"]
    names = [f"{s}-{i}" for s in (1, 2) for i in (1, 2, 3)]
    for n, (h, e) in zip(names, r["run"]):
        out.append(f"{n} {e['q']:5.3f} {e['c']:5.0f} {e['p']:6.4f} {e['j']:5.2f} {e['y']:.4f} {e['beta']:.4f}"
                   f" {e['cp']:5.2f} {e['qc']:.3f} {e['cc']:5.0f} {1000 * e['drop']:5.2f}")
    out.append(f"p {r['p']:.4f} MPa, pump flow {r['q']:.4f}, feed {r['c']:.2f} mg/L, permeate {r['cp']:.3f} mg/L")
    out.append(f"concentrate {r['cc']:.1f} mg/L, drop {r['drop'] * 1000:.2f} kPa, first {r['first']:.3f}, last {r['last']:.3f}")
    out.append(f"least concentrate of a housing {r['least']:.3f} m3/h, highest element recovery {r['ymax']:.4f}")
    return out


def main():
    use, day = needs()
    write_output(__file__, "a_need", ["permeate of the design day, m3/d"] + [f"  {k:20s} {v:8.4f}" for k, v in use.items()]
                 + [f"  total                {day:8.4f}", f"  elements by the data sheet: {day / D('membrane_test_flow'):.3f}",
                    f"  mean over 24 h {day / 24:.4f}, highest hour {max(D('permeate_hourly_demand')):.4f} m3/h",
                    f"  steam share {100 * use['generators'] / day:.2f} %",
                    f"  dialysis with its concentrate {100 * (use['dialysis'] + use['second_concentrate']) / day:.1f} %"])

    hours = D("first_pass_run_hours")
    rows = [f"{day / hours:.4f} m3/h -> {up(day / hours, .1):.1f}; real hours {day / D('first_pass_permeate_flow'):.3f}"]
    for s in ("_low", "", "_high"):
        d = D("permeate_design_day" + s)
        q = up(d / hours, .1)
        n = q * 1000 / D("first_pass_design_flux") / M.AREA
        rows.append(f"{s or 'expected':9s} day {d:7.3f}  /18 {d / hours:.3f}  train {q:.1f}  area {q * 50:.0f} m2  n {n:.2f} -> {up(n, 3):.0f}"
                    f"  hours {d / q:.1f}")
    q1 = D("first_pass_permeate_flow")
    rows += [f"elements at design flux {q1 * 1000 / 20 / M.AREA:.3f}; mean flux {q1 * 1000 / 9 / M.AREA:.3f}",
             f"high day with one train of 1.2: {D('permeate_design_day_high') / q1:.2f} h; two together {D('permeate_design_day_high') / 2 / q1:.2f} h",
             f"spare capacity of one train {24 * q1 - day:.3f} m3/d = {q1 - day / 24:.4f} m3/h",
             f"carbon time, one train {D('carbon_volume_total') / 1000 / (q1 / .7) * 60:.2f} min; two trains {D('carbon_volume_total') / 1000 / (2 * q1 / .7) * 60:.2f} min"]
    for hrs in (16, 18, 20, 24):
        q = up(day / hrs, .1)
        rows.append(f"run {hrs} h: {day / hrs:.3f} -> {q:.1f} m3/h, elements {q * 1000 / 20 / M.AREA:.2f} -> {up(q * 1000 / 20 / M.AREA, 3):.0f},"
                    f" a 4 h stop is made up in {4 * day / 24 / (q - day / 24):.1f} h")
    for hrs in (4, 8, 12):
        miss = hrs * day / 24
        rows.append(f"outage {hrs} h: mean demand {miss:.2f} m3; recovered by one train in {miss / (q1 - day / 24):.1f} h, by two in {miss / (2 * q1 - day / 24):.1f} h")
    flux3 = q1 * 1000 / 3 / M.AREA
    rows.append(f"three elements for 1.2 m3/h: flux {flux3:.1f}, NDP needed in winter, aged {flux3 / (M.SHEET['A'] * M.tcf(10) * .8):.3f} MPa;"
                f" each {q1 * 24 / 3:.1f} m3/d")
    write_output(__file__, "b_trains", [y for x in rows for y in wrap(x)])

    rows = []
    for s in ("", "_kabul"):
        si, t, lim = D("raw_silica" + s), D("raw_water_temperature_winter" + s), silica_limit(s)
        y = down(lim, .05)
        w = raw(s)
        cf = 1 / (1 - y)
        tds = sum(w.values()) + si
        lsi0 = langelier(w["calcium"], w["bicarbonate"], tds, D("raw_ph" + s))
        lsi = langelier(w["calcium"] * cf, w["bicarbonate"] * cf, tds * cf, D("raw_ph" + s) + math.log10(cf))
        v = softened(s)
        soft_tds = sum(v.values()) + si
        lsis = langelier(v["calcium"] * cf, v["bicarbonate"] * cf, soft_tds * cf, D("raw_ph" + s) + math.log10(cf))
        rows += [f"{s or 'herat'}: silica {si}, {t} C, solubility {solubility(t):.3f}, limit {lim:.5f} -> {y:.2f}",
                 f"  concentrate {si * cf:.2f} mg/L, at the wall {1.1 * si * cf:.2f}; CF {cf:.3f}",
                 f"  Langelier raw {lsi0:.4f}, concentrate raw {lsi:.4f}, softened {lsis:.4f}",
                 f"  Ca, HCO3, TDS raw {w['calcium']:.1f} {w['bicarbonate']:.0f} {tds:.1f}; softened Ca {v['calcium']:.3f}, Na {v['sodium']:.1f}, TDS {soft_tds:.2f}",
                 f"  osmotic pressure softened {osmotic(v, si):.6f} MPa, raw {osmotic(w, si):.6f}",
                 f"  sum of mmol/L softened {sum(v[k] / MOLAR[k] for k in MOLAR) + si / 60.084:.4f}"]
    sv = softened()
    rows += ["softened, mg/L: " + ", ".join(f"{k} {v:.1f}" for k, v in sv.items())]
    for y in (.5, .6, .7, .75, .8):
        day_ = day / y
        rows.append(f"recovery {y:.2f}: silica at the wall {1.1 * 22 / (1 - y):6.1f}; feed {day_:.2f}, concentrate {day_ - day:.2f} m3/d")
    for t in (8, 10, 15, 20, 26):
        rows.append(f"  {t} C: solubility {solubility(t):.1f}, limit Herat {1 - 1.1 * 22 / solubility(t):.3f}")
    write_output(__file__, "c_recovery", [y for x in rows for y in wrap(x)])

    # balances
    q1, y = D("first_pass_permeate_flow"), D("first_pass_recovery")
    share, cf = feed_mix()
    w = project()
    s = project(season="summer")
    fday = day / y
    back = D("second_pass_concentrate_design_day")
    rows = [f"feed {q1 / y:.4f}, concentrate {q1 / y - q1:.4f}, recycle {w['recycle']:.4f}, pump {w['q']:.4f} m3/h",
            f"day: feed {fday:.3f}, concentrate {fday - day:.4f}, second-pass concentrate {back:.4f}, softened {fday - back:.4f}",
            f"share of second-pass concentrate {share:.5f}; fresh feed {cf:.2f} mg/L",
            f"pump suction by hand: {(q1 / y * cf + w['recycle'] * w['cc']) / w['q']:.2f}",
            f"salt in kg/d: softened {(fday - back) * D('softened_tds') / 1000:.3f}, back {back * D('second_pass_concentrate_tds') / 1000:.3f},"
            f" concentrate {(fday - day) * w['cc'] / 1000:.3f}, permeate {day * w['cp'] / 1000:.3f}",
            f"concentrate if no salt passed {cf / (1 - y):.1f}; with recycle, element recovery of the train {q1 / w['q']:.4f}",
            f"softened water per permeate used {(fday - back) / (day - back):.4f}",
            f"system rejection summer {1 - s['cp'] / cf:.5f}, winter {1 - w['cp'] / cf:.5f}"]
    write_output(__file__, "d_balance", [y for x in rows for y in wrap(x)])

    d = M.SHEET
    rows = [f"{k} {v:.6g}" for k, v in d.items()] + ["TCF " + ", ".join(f"{t}: {M.tcf(t):.4f}" for t in (8, 10, 15, 20, 25, 26))]
    write_output(__file__, "e_sheet", [y for x in rows for y in wrap(x)])
    write_output(__file__, "f_winter", table(w))
    write_output(__file__, "g_summer", table(s))
    kw_, ks = project("_kabul"), project("_kabul", "summer")
    write_output(__file__, "h_kabul", [f"fresh feed {feed_mix('_kabul')[1]:.2f} mg/L"] + table(kw_) + table(ks)
                 + [f"system rejection summer {1 - ks['cp'] / feed_mix('_kabul')[1]:.5f}",
                    f"concentrate {day / .6 - day:.3f} m3/d; softened per permeate used {(day / .6 - back) / (day - back):.4f}"])
    day_and_steps(day)
    # hand estimate of the winter pressure
    j = q1 * 1000 / 9 / M.AREA
    a = d["A"] * M.tcf(10) * .8
    yy = q1 / w["q"]
    cm = w["c"] * M.mean_ratio(yy)
    b1 = M.beta(1 - (1 - yy) ** (1 / 6))
    pim = D("softened_osmotic_pressure") / D("softened_tds") * (b1 * cm - w["cp"])
    write_output(__file__, "i_hand", [y for x in [
        f"J {j:.3f}, A {a:.3f}, NDP {j / a:.4f}; y {yy:.4f}, mean ratio {M.mean_ratio(yy):.4f}, mean c {cm:.0f}, beta {b1:.4f}",
        f"osmotic {pim:.4f}, half drop {w['drop'] / 2:.4f}, back 0.05: P {j / a + pim + w['drop'] / 2 + .05:.4f} against {w['p']:.4f}",
        f"B aged winter {d['B'] * M.tcf(10) * 1.5:.4f}; hand permeate {d['B'] * M.tcf(10) * 1.5 * b1 * cm / j:.2f} against {w['cp']:.2f}"] for y in wrap(x)])
    # envelope
    with open(os.path.join(DATA, "ch28-envelope.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["t", "pnew", "pold", "cnew", "cold"])
        for t in range(8, 29):
            r = [M.operate(q1, y, cf, t, age_a=x, age_b=z) for x, z in ((1, 1), (.8, 1.5))]
            c.writerow([t, *(f"{x['p']:.4f}" for x in r), *(f"{x['cp']:.3f}" for x in r)])
    with open(os.path.join(DATA, "ch28-silica.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["y", "herat", "kabul"])
        for i in range(40, 81):
            c.writerow([i, f"{1.1 * 22 / (1 - i / 100):.2f}", f"{1.1 * 28 / (1 - i / 100):.2f}"])
    with open(os.path.join(DATA, "ch28-elements.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["n", "p", "pi", "need", "j"])
        pi = D("softened_osmotic_pressure") / D("softened_tds")
        for i, (_, e) in enumerate(w["run"], 1):
            c.writerow([i, f"{e['p'] - e['drop'] / 2 - .05:.4f}", f"{pi * (e['wall'] - e['cp']):.4f}", f"{e['j'] / a:.4f}", f"{e['j']:.2f}"])


def day_and_steps(day):
    """Data of two figures: the hours of the day, and the steps from data sheet to order."""
    with open(os.path.join(DATA, "ch28-day.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["h", "q"])
        prof = D("permeate_hourly_demand")
        c.writerows([[h, f"{q:.4f}"] for h, q in enumerate(prof + prof[-1:])])
    n0, hrs = day / D("membrane_test_flow"), D("first_pass_run_hours")
    steps = [n0, n0 * 24 / hrs, day / hrs * 1000 / D("first_pass_design_flux") / M.AREA, D("first_pass_elements"),
             D("first_pass_elements") * D("first_pass_trains")]
    with open(os.path.join(DATA, "ch28-steps.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["n", "e"])
        c.writerows([[i, f"{x:.2f}"] for i, x in enumerate(steps, 1)])


def wrap(x, n=78):
    out = []
    while len(x) > n:
        i = x.rfind(" ", 0, n)
        out.append(x[:i])
        x = "      " + x[i + 1:]
    return out + [x]


if __name__ == "__main__":
    main()
