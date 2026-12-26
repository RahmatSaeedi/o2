"""Every number printed in chapter 27, the plot data and the values handed over.

    python companion/ch27/ch27_results.py
"""
import csv
import math
import os
import sys

from ch27_pretreatment import (EQ_CACO3, HERE, M_CACO3, M_NACL, activation_energy, bed_gradient, bypass,
                               channelled, concentrate_index, concentrate_langelier, design, expansion,
                               fluidisation_velocity, fluidised_porosity, plant, porosity_richardson_zaki, rate_at, rate_needed, raw_water,
                               remaining, resin_calcium, return_flow, run_volume, salt_min, selectivity, smbs_ratio,
                               softened, terminal_velocity, water, write_output)
from bookdata import publish
from ch12_water import conductivity as kappa

def conductivity(mg):
    """uS/cm at 25 C, with the ionic-strength correction of chapter 12."""
    return kappa(mg)[-1]


DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
SITES = (("Herat", ""), ("Kabul", "_kabul"))
SAND, ANTHRACITE = (0.45e-3, 1650.0, 0.42, 0.5), (0.75e-3, 500.0, 0.50, 0.3)   # grain, drho, porosity, depth
RESIN, CARBON = (0.65e-3, 0.37), (1.0e-3, 0.42)
UFC = ((80, 43.450), (120, 55.130), (160, 61.615), (240, 73.290))              # g NaCl/L, g CaCO3/L


def save(name, head, rows):
    with open(os.path.join(DATA, f"ch27-{name}.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        w.writerows([[f"{x:.6g}" for x in r] for r in rows])


def report(name, lines):
    out = []
    for x in lines:
        while len(x) > 78:
            cut = x.rfind(" ", 0, 78)
            out.append(x[:cut])
            x = "      " + x[cut + 1:]
        out.append(x)
    write_output(__file__, name, out)


def root(f, lo, hi):
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return lo


def selection():
    out, limits = [], {}
    for name, s in SITES:
        n = 1 / (1 - design("first_pass_recovery", s))
        out.append(f"{name}: concentration factor {n:.3f}; index of the concentrate at 25 C:")
        out.append(f"  not softened: speciation {concentrate_index(s):+.2f}, short formula {concentrate_langelier(s):+.2f}")
        out.append(f"  not softened, winter {design('raw_water_temperature_winter', s):.0f} C: "
                   f"{concentrate_index(s, None, design('raw_water_temperature_winter', s)):+.2f}")
        for h in (2, 5, 10, 20, 50):
            out.append(f"  feed hardness {h:3d} mg/L: {concentrate_index(s, h):+.2f}  short {concentrate_langelier(s, h):+.2f}")
        limits[s] = root(lambda h: concentrate_index(s, h), 1, 100)
        short = root(lambda h: concentrate_langelier(s, h), 1, 100)
        out.append(f"  index 0 at feed hardness {limits[s]:.1f} mg/L; short formula {short:.1f}")
        share = (limits[s] - 5) / (design("raw_hardness", s) - 5)
        out.append(f"  reached by a bypass of {100 * share:.2f} % of raw water (leakage 5 mg/L)")
        n2 = n * (1 - return_flow() / design("first_pass_feed_flow", s))
        lim2 = root(lambda h: concentrate_index(s, h, second_pass=True), 1, 100)
        out.append(f"  while the second pass runs: factor {n2:.2f}, not softened "
                   f"{concentrate_index(s, second_pass=True):+.2f}, at 5 mg/L {concentrate_index(s, 5, second_pass=True):+.2f}, "
                   f"index 0 at {lim2:.1f} mg/L")
        if not s:
            raw, si = design("raw_langelier_index"), concentrate_index()
            hand = raw + 3 * math.log10(n)
            out.append(f"  by hand {hand:.2f}: limit {design('raw_hardness') * 10 ** -hand:.1f} mg/L; from the program's "
                       f"{si:.2f}: {design('raw_hardness') * 10 ** -si:.1f}; recovery 0.25: "
                       f"{raw + 3 * math.log10(1 / .75):+.2f}")
    out.append(f"at the wall, factor 1.1: calcium and bicarbonate {2 * math.log10(1.1):.2f}, with pH {3 * math.log10(1.1):.2f}")
    save("index", ["h", "herat", "kabul"], [[h, concentrate_index("", h), concentrate_index("_kabul", h)]
                                          for h in [1.0 * 1.25 ** i for i in range(26)] if h <= 268])
    report("selection", out)
    return limits


def filters():
    p, v = plant(), design("filter_design_flow")
    need = math.sqrt(4 * v / design("filter_velocity") / math.pi)
    u = v / p["area"]
    out = [f"design flow {design('first_pass_feed_flow'):.3f} + {p['process']:.2f}/16 x 2.5 = {p['filter_flow']:.2f} m3/h",
           f"diameter needed {need:.3f} m, chosen 0.85 m, area {p['area']:.4f} m2, velocity {u:.2f} m/h"]
    for t in (10, 26):
        rho, mu = water(t)
        drops = [bed_gradient(u / 3600, g, e, rho, mu) * L / 1000 for g, d, e, L in (SAND, ANTHRACITE)]
        out.append(f"{t} C: rho {rho:.1f} kg/m3, mu {mu * 1e3:.3f} mPa s; clean drop sand {drops[0]:.2f}, "
                   f"anthracite {drops[1]:.2f}, sum {sum(drops):.2f} kPa")
        g, d, e, L = SAND
        visc = 150 * mu * (1 - e) ** 2 * (u / 3600) / (e ** 3 * g ** 2) * L / 1000
        out.append(f"   viscous part of the sand {visc:.2f} kPa; weight under water: sand "
                   f"{(1 - e) * d * 9.80665 * L / 1000:.2f}, anthracite "
                   f"{(1 - ANTHRACITE[2]) * ANTHRACITE[1] * 9.80665 * ANTHRACITE[3] / 1000:.2f} kPa")
        for name, (g, d, e, L) in (("sand", SAND), ("anthracite", ANTHRACITE)):
            z = porosity_richardson_zaki(35 / 3600, g, d, rho, mu, e)
            out.append(f"   {name}: second route, Richardson-Zaki: falls alone at "
                       f"{terminal_velocity(g, d, rho, mu) * 3600:.0f} m/h; at 35 m/h porosity {z:.3f}, expansion "
                       f"{100 * expansion(z, e):.0f} %")
            eps = [fluidised_porosity(w / 3600, g, d, rho, mu, e) for w in (20, 35, 45)]
            out.append(f"   {name}: carried above {fluidisation_velocity(g, d, e, rho, mu) * 3600:.1f} m/h; "
                       f"expansion at 20/35/45 m/h " + "/".join(f"{100 * expansion(x, e):.0f}" for x in eps) + " %")
    rho, mu = water(10)
    for g in (0.35e-3, 0.5e-3):
        out.append(f"sand {g * 1e3} mm at 10 C, 35 m/h: expansion "
                   f"{100 * expansion(fluidised_porosity(35 / 3600, g, 1650, rho, mu, .42), .42):.0f} %")
    for w in (35, 40, 45, 50):
        out.append(f"backwash {w} m/h: {w * p['area']:.1f} m3/h, {w * p['area'] / 6:.2f} m3 in 10 min")
    a2 = math.pi / 4 * 0.6 ** 2
    v35 = design("first_pass_feed_flow") + p["process"] / 16 * 3.5
    out += [f"peak factor 3.5: {v35:.2f} m3/h, diameter {math.sqrt(4 * v35 / 10 / math.pi):.2f} m",
            f"rinse to drain 10 min at the design flow: {v / 6:.2f} m3/d",
            f"final rinse of the resin together with the peak: {2 * v:.1f} m3/h, {2 * v / p['area']:.1f} m/h"]
    out += [f"backwash / service flow {35 * p['area'] / v:.2f}",
            f"two filters 0.60 m: area {a2:.4f} each, {2 * a2:.4f} together; velocity {v / 2 / a2:.1f} m/h, "
            f"one out {v / a2:.1f} m/h; backwash {35 * a2:.1f} m3/h",
            f"rejected water of the filter: {100 * p['backwash'] / p['raw']:.1f} % of raw water"]
    rows = []
    for w in [0.5 * i for i in range(0, 101)]:
        row = [w]
        for t in (10, 26):
            r, m = water(t)
            row.append(100 * expansion(fluidised_porosity(max(w, .01) / 3600, *SAND[:2], r, m, SAND[2]), SAND[2]))
            row.append(100 * expansion(fluidised_porosity(max(w, .01) / 3600, *ANTHRACITE[:2], r, m, ANTHRACITE[2]),
                                       ANTHRACITE[2]))
        rows.append(row)
    save("expansion", ["u", "sand10", "anth10", "sand26", "anth26"], rows)
    report("filters", out)


def exchange():
    w = raw_water()
    ct = design("raw_cation_charge") / 1000
    hard = design("raw_hardness") / EQ_CACO3 / 1000
    x = hard / ct
    brine = 100 * 1.07 / M_NACL                                          # 10 % by mass, 1.07 kg/L
    k = selectivity()
    out = [f"magnesium: share of the hardness {100 * w['Mg'] / 24.305 * 2 / (hard * 1000):.0f} %, K 2.59/1.56^2 = "
           f"{2.59 / 1.56 ** 2:.2f}"]
    out += [f"cations {ct * 1000:.2f} meq/L, hardness {hard * 1000:.3f} meq/L, x {x:.3f}",
           f"K {k:.3f}; K q/c: raw water {k * 2 / ct:.0f}, brine {brine:.2f} eq/L: {k * 2 / brine:.2f}",
           f"resin in contact with raw water: right side {k * 2 / ct * x / (1 - x) ** 2:.0f}, y = {resin_calcium(x, ct):.3f}",
           f"same x in brine: y = {resin_calcium(x, brine):.3f}"]
    for f in (.5, 2):
        out.append(f"K x {f}: raw y {resin_calcium(x, ct, k * f):.3f}, brine y {resin_calcium(x, brine, k * f):.3f}")
    s = softened(w, 5 / design("raw_hardness"))
    out += [f"sodium {w['Na']:.0f} -> {s['Na']:.1f} mg/L; sum of ions and silica "
            f"{sum(w.values()) + 22:.1f} -> {sum(s.values()) + 22:.1f} mg/L",
            f"conductivity {conductivity(w):.0f} -> {conductivity(s):.0f} uS/cm "
            f"({100 * (conductivity(s) / conductivity(w) - 1):+.1f} %)"]
    k1 = raw_water("_kabul")
    s1 = softened(k1, 5 / design("raw_hardness", "_kabul"))
    out.append(f"Kabul: sum {sum(k1.values()) + 28:.1f} -> {sum(s1.values()) + 28:.1f} mg/L, sodium {s1['Na']:.0f}")
    save("exchange", ["x", "raw", "brine"], [[i / 100, resin_calcium(i / 100, ct), resin_calcium(i / 100, brine)]
                                          for i in range(0, 100)])
    report("exchange", out)


def softener():
    out = [f"1 eq/L = {EQ_CACO3:.2f} g CaCO3/L; smallest salt {salt_min():.3f} g NaCl per g CaCO3",
           f"project: 120/50 = {120 / 50:.2f} g/g = {120 / 50 / salt_min():.2f} times; used share "
           f"{100 * salt_min() / 2.4:.0f} %"]
    for name, s in SITES:
        p, h = plant(s), design("raw_hardness", s)
        need = p["load"] * 1000 / 50
        vol = run_volume(50, 300, h)
        out += [f"{name}: water {p['to_ro']:.2f} + {p['process']:.2f} = {p['soft']:.2f} m3/d; hardness {h:.1f}; "
                f"load {p['load']:.2f} kg/d",
                f"  resin for one regeneration a day {need:.0f} L; volume of one run {vol:.1f} m3",
                f"  regenerations {p['regenerations']:.3f} 1/d, every {24 / p['regenerations']:.1f} h; salt "
                f"{p['salt']:.1f} kg/d; waste {p['brine']:.2f} m3/d",
                f"  chloride in the waste {p['salt'] * 35.453 / M_NACL / p['brine']:.1f} g/L from the salt alone"]
    load = plant()["load"]
    out.append("salt dose g/L, capacity g/L (UFC table), regenerations/d, salt kg/d, g/g, waste m3/d")
    for dose, q in UFC:
        n = load * 1000 / q / 300
        out.append(f"  {dose:4d} {q:7.2f} {n:6.2f} {n * 300 * dose / 1000:6.1f} {dose / q:5.2f} {n * 2.1:5.2f}")
    v = design("filter_design_flow")
    a = math.pi / 4 * 0.6 ** 2
    rho, mu = water(10)
    drop = bed_gradient(v / a / 3600, *RESIN, rho, mu) * 0.3 / a / 1000
    out += [f"vessel 0.60 m: area {a:.4f} m2, bed {0.3 / a:.2f} m, velocity {v / a:.1f} m/h, {v / 0.3:.1f} BV/h, "
            f"height with 75 % free {1.75 * 0.3 / a:.2f} m",
            f"  drop at 10 C {drop:.0f} kPa = {drop / (0.3 / a):.0f} kPa/m",
            f"  only the RO train: {design('first_pass_feed_flow') / 0.3:.1f} BV/h, "
            f"{design('first_pass_feed_flow') / a:.1f} m/h"]
    salt = 0.12 * 300
    brine = salt / 0.10 / 1070 * 1000
    slow, fast, back = 600, 7 * 300 - brine - 600, 0.75 * 300
    out += [f"one regeneration: {salt:.0f} kg salt, {brine:.0f} L brine = {brine / 300:.2f} BV, slow rinse 600 L, "
            f"final rinse {fast:.0f} L = {fast / 300:.2f} BV",
            f"  minutes: brine {brine / 900 * 60:.0f}, slow {slow / 900 * 60:.0f}, final {fast / 5280 * 60:.0f}, "
            f"settle 5, backwash {back / (20 * a * 1000) * 60:.0f}",
            f"  backwash {back:.0f} L more: {(2100 + back) / 300:.2f} BV"]
    total = brine / 900 * 60 + slow / 900 * 60 + fast / 5280 * 60 + 5 + back / (20 * a * 1000) * 60
    out.append(f"  together {total:.0f} min = {total / 60:.1f} h")
    for up in (1.05, 1.10, 1.15, 1.20):
        h = design("raw_hardness") * up
        late = max(0, 1 - 1 / up)
        out.append(f"hardness {h:.0f} with the meter still at 268: last {100 * late:.0f} % of the run hard, mean "
                   f"{(1 - late) * 5 + late * h:.0f} mg/L")
    report("softener", out)


def leaks():
    h = design("raw_hardness")
    out = [f"bypass {100 * x:4.1f} %: hardness {bypass(x, h, 5):5.1f} mg/L, index "
           f"{concentrate_index('', bypass(x, h, 5)):+.2f}" for x in (0, .005, .01, .02, .05, .10)]
    out.append(f"bypass that gives 10 mg/L: {100 * 5 / (h - 5):.1f} %; hardness carried at 2 % bypass: "
               f"{bypass(.02, h, 5) * plant()['to_ro']:.0f} g/d to the RO")
    out.append(f"antiscalant 3 mg/L on {plant()['to_ro']:.1f} m3/d: {3 * plant()['to_ro']:.0f} g/d")
    pr = plant()["process"] * h / 1000
    out.append(f"softener for process water only: {pr:.2f} kg CaCO3/d, salt {pr * 2.4:.1f} kg/d")
    report("leaks", out)


def carbon():
    c0, run = design("raw_free_chlorine"), design("first_pass_run_hours_design_day")
    out = [f"chlorine {c0} mg/L x {run:.2f} h/d = {c0 * run:.2f} mg h/(L d): 200 to 1000 in "
           f"{200 / c0 / run:.0f} to {1000 / c0 / run:.0f} days"]
    for name, s in SITES:
        p = plant(s)
        for beds, t in ((2, p["contact"]), (1, p["contact"] / 2)):
            out.append(f"{name}: {beds} bed(s) {t:.2f} min; k needed 0.5 -> 0.1: {rate_needed(.5, .1, t):.5f} 1/s; "
                       f"2 -> 0.1: {rate_needed(2, .1, t):.5f}")
    flow = 0.040 / 3600 / 0.096e-3
    out.append(f"bench column: Q/V = {flow:.4f} 1/s, contact {1 / flow:.2f} s")
    for name, a, b in (("B", 1.07, 1.62), ("C", 0.09, 2.80)):
        k30, k15 = flow * math.log(4.5 / a), flow * math.log(4.5 / b)
        ea = activation_energy(k15, 15, k30, 30)
        out.append(f"carbon {name}: k30 {k30:.3f}, k15 {k15:.3f} 1/s, energy {ea / 1000:.0f} kJ/mol, "
                   f"at 10 C {rate_at(k15, 15, ea, 10):.3f}, at 8 C {rate_at(k15, 15, ea, 8):.3f}")
    kf = flow * math.log(4.5 / .09)
    k15c = flow * math.log(4.5 / 2.8)
    k8 = rate_at(k15c, 15, activation_energy(k15c, 15, kf, 30), 8)
    t1 = plant("_kabul")["contact"] / 2
    out += [f"half time: k 0.030: {math.log(2) / .030:.0f} s, k {k8:.3f}: {math.log(2) / k8:.0f} s",
            f"one Kabul bed {t1:.2f} min at k {k8:.3f}: remaining {remaining(k8, t1):.1e}; needed/measured "
            f"{k8 / rate_needed(.5, .1, t1):.1f}"]
    for share in (.05, .1, .2, .3):
        out.append(f"channel share {share:.2f}: 0.5 mg/L leaves as {.5 * channelled(share, k8, 10.15):.3f} (10.15 min), "
                   f"{.5 * channelled(share, k8, 8.7):.3f} (8.7 min)")
    gone = c0 * plant()["to_ro"]
    out.append(f"chlorine {gone:.1f} g/d uses {gone * 12.011 / (2 * 70.90):.2f} g carbon/d = "
               f"{gone * 12.011 / (2 * 70.90) * 365 / 1000:.2f} kg/a")
    a = math.pi / 4 * .45 ** 2
    q = design("first_pass_feed_flow")
    rho, mu = water(10)
    out += [f"bed 145 L in 0.45 m: area {a:.4f}, depth {.145 / a:.2f} m, velocity {q / a:.1f} m/h, drop at 10 C "
            f"{bed_gradient(q / a / 3600, *CARBON, rho, mu) * .145 / a / 1000:.1f} kPa per bed"]
    qk = design("first_pass_feed_flow", "_kabul")
    back = design("second_pass_permeate_flow") * (1 / design("second_pass_recovery") - 1)
    out += [f"Kabul: volume for 10 min {qk * 1000 / 6:.0f} L; 340 L gives {340 / qk * .06:.1f} min there, "
            f"{340 / q * .06:.1f} min in Herat",
            f"second-pass concentrate {back:.4f} m3/h entering after the carbon: Herat {290 / (q - back) * .06:.1f}, "
            f"Kabul {290 / (qk - back) * .06:.1f} min; with the second pass stopped 10.1 and 8.7"]
    save("carbon", ["t"] + ["k003", "k010", "k019"],
         [[i / 20] + [max(100 * remaining(k, i / 20), 1e-3) for k in (.003, .010, .019)] for i in range(0, 241)])
    report("carbon", out)


def dosing():
    q, c0 = design("first_pass_feed_flow"), design("raw_free_chlorine")
    m = 3 * c0 * q
    out = [f"SMBS needed {smbs_ratio():.3f} g per g chlorine; practice 3.0: factor {3 / smbs_ratio():.2f}",
           f"dose {m:.2f} g/h = {m / 100 * 1000:.1f} mL/h of 100 g/L; per day {3 * c0 * plant()['to_ro']:.1f} g; "
           f"seven days of solution {m / 100 * 7 * design('first_pass_run_hours_design_day'):.1f} L",
           f"ten minutes in the cylinder {m / 100 * 1000 / 6:.1f} mL",
           f"chlorine appears when the pump gives less than {100 * smbs_ratio() / 3:.0f} % of its dose"]
    for share in (1, .6, .45, .3, 0):
        out.append(f"  dose {100 * share:3.0f} %: chlorine left {max(0, c0 - share * 3 * c0 / smbs_ratio()):.2f} mg/L")
    report("dosing", out)


def scenario(name):
    """Rows of the design program for low or high demand; only some of them are in the handover file."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "design"))
    import design_all
    return design_all.design(scenario=name)


def whole():
    p, h, cl = plant(), design("raw_hardness"), design("raw_chloride")
    rows = [("raw water", p["raw"], h), ("backwash to drain", p["backwash"], h), ("brine and rinse", p["brine"], None),
            ("softened, to RO", p["to_ro"], 5), ("softened, process", p["process"], 5)]
    out = [f"{n:22s} {v:7.2f} m3/d  hardness {'' if x is None else f'{x:.0f}'}" for n, v, x in rows]
    taken = p["soft"] * (h - 5) / 1000
    out += [f"hardness taken by the resin {taken:.2f} kg/d (load without the leakage {p['load']:.2f})",
            f"chloride of the salt {p['salt'] * 35.453 / M_NACL:.1f} kg/d; raw water carries {p['raw'] * cl / 1000:.1f} kg/d",
            f"softened water / raw water {100 * p['soft'] / p['raw']:.1f} %; losses {100 * p['brine'] / p['raw']:.1f} % "
            f"brine, {100 * p['backwash'] / p['raw']:.1f} % backwash",
            f"salt for 30 mean days {30 * p['salt'] * design('mean_to_design_day_ratio'):.0f} kg; for 30 design days "
            f"{30 * p['salt']:.0f} kg; year {design('salt_per_year') / 1000:.1f} t",
            f"availability {design('pretreatment_mtbf'):.0f}/({design('pretreatment_mtbf'):.0f}+"
            f"{design('pretreatment_mttr'):.0f}) = {6000 / 6008:.5f}, {8760 * 8 / 6008:.1f} h/a",
            f"raw water, low / expected / high demand: {design('raw_water_design_day_low'):.1f} / {p['raw']:.1f} / "
            f"{design('raw_water_design_day_high'):.1f} m3/d"]
    raw, bw, br, so = p["raw"], p["backwash"], p["brine"], p["soft"]
    out += ["balance over the line, kg/d (rinse water is raw water):",
            f"  hardness in {raw * h / 1000:.2f} = backwash {bw * h / 1000:.2f} + waste {taken + br * h / 1000:.2f} "
            f"+ soft water {so * 5 / 1000:.2f}",
            f"  chloride in {raw * cl / 1000:.2f} + salt {p['salt'] * 35.453 / M_NACL:.2f} = backwash "
            f"{bw * cl / 1000:.2f} + waste {p['salt'] * 35.453 / M_NACL + br * cl / 1000:.2f} + soft water "
            f"{so * cl / 1000:.2f}"]
    for name in ("low", "high"):                       # the design program sizes the filter again in these cases
        c = scenario(name)
        f = c["softened_water_design_day"] / so
        out.append(f"{name} demand: soft water {c['softened_water_design_day']:.2f} m3/d, factor {f:.3f}, regenerations "
                   f"{f * p['regenerations']:.2f}, salt {f * p['salt']:.1f} kg/d; line {c['filter_design_flow']:.2f} m3/h = "
                   f"{c['filter_design_flow'] / p['area']:.1f} m/h in the 0.85 m filter; 290 L of carbon "
                   f"{.29 / c['first_pass_feed_flow'] * 60:.1f} min; Kabul with the same factor "
                   f"{f * plant('_kabul')['regenerations']:.2f} regenerations, {24 / f / plant('_kabul')['regenerations']:.1f} h")
    year = p["salt"] * design("mean_to_design_day_ratio") * design("working_days_per_year")
    out += [f"salt of a year {p['salt']:.1f} x {design('mean_to_design_day_ratio'):.3f} x {design('working_days_per_year')} = {year:.0f} kg",
            f"soft-water tank for 4 h of mean process flow {p['process'] / 16 * 4:.1f} m3",
            f"backwash every second day saves {bw / 2:.2f} m3/d; raw water with backwash at 50 m/h {raw + bw * 15 / 35:.1f} m3/d"]
    a = math.pi / 4 * .6 ** 2
    rho, mu = water(10)
    v, q = design("filter_design_flow"), design("first_pass_feed_flow")
    f = sum(bed_gradient(v / p["area"] / 3600, g, e, rho, mu) * L / 1000 for g, d, e, L in (SAND, ANTHRACITE))
    s = bed_gradient(v / a / 3600, *RESIN, rho, mu) * .3 / a / 1000
    ac = math.pi / 4 * .45 ** 2
    c = 2 * bed_gradient(q / ac / 3600, *CARBON, rho, mu) * .145 / ac / 1000
    out += [f"clean drops kPa: filter {f:.0f}, softener {s:.0f}, carbon {c:.0f}; sum {f + s + c:.0f}",
            f"with filter +60 and cartridge at 100: {f + s + c + 60 + 100:.0f}; plus 200 at the pump: "
            f"{f + s + c + 360:.0f} kPa gauge"]
    k = plant("_kabul")
    out += [f"Kabul: raw {k['raw']:.1f}, soft {k['soft']:.2f}, load {k['load']:.2f}, ratio {k['load'] / p['load']:.3f} = "
            f"{design('raw_hardness', '_kabul') / h:.3f} x {k['soft'] / p['soft']:.3f}",
            f"Kabul filter flow {k['filter_flow']:.2f} m3/h, velocity {k['filter_flow'] / p['area']:.2f} m/h; "
            f"resin for one regeneration a day {k['load'] * 20:.0f} L"]
    kp = k["process"] * design("raw_hardness", "_kabul") / 1000
    out += [f"Kabul with softened process water only: load {kp:.2f} kg/d, salt {kp * 2.4:.1f} kg/d",
            f"500 L in 0.75 m: bed {.5 / (math.pi / 4 * .75 ** 2):.2f} m, velocity "
            f"{k['filter_flow'] / (math.pi / 4 * .75 ** 2):.1f} m/h; run {run_volume(50, 500, design('raw_hardness', '_kabul')):.1f} m3",
            f"Kabul salt per year {design('salt_per_year', '_kabul') / 1000:.1f} t"]
    for name, x in (("water +10 %", 1.1), ("hardness +10 %", 1.1), ("capacity 55 g/L", 50 / 55.13)):
        out.append(f"  {name}: regenerations {p['regenerations'] * x:.2f}, salt {p['salt'] * x:.1f}")
    report("whole", out)


def examples():
    # 1: clinic, 9 m3/d, 350 mg/L, 40 g/L at 80 g/L salt
    load = 9 * 350 / 1000
    out = [f"ex 1: load {load:.2f} kg/d; three days {3 * load * 1000 / 40:.0f} L; 250 L: run "
           f"{run_volume(40, 250, 350):.1f} m3 = {run_volume(40, 250, 350) / 9:.2f} d; salt {250 * .08:.0f} kg, "
           f"{250 * .08 / run_volume(40, 250, 350) * 9:.1f} kg/d; sodium +{load * 1000 / 9 / EQ_CACO3 * 22.99:.0f} mg/L",
           f"      salt/minimum {80 / 40 / salt_min():.2f}"]
    # 2: carbon log: 1.2 mg/L in, 0.06 between the beds, 6 min per bed
    k = math.log(1.2 / .06) / 360
    out += [f"ex 2: k {k:.5f} 1/s; after two beds {1.2 * remaining(k, 12):.4f}; limit 0.1 between beds when k = "
            f"{rate_needed(1.2, .1, 6):.5f} ({100 * rate_needed(1.2, .1, 6) / k:.0f} %)",
            f"      flow +30 %: between beds {1.2 * remaining(k, 6 / 1.3):.3f}, after both {1.2 * remaining(k, 12 / 1.3):.4f}"]
    # 3: valve leak found from hardness 9 in a 420 mg/L water, leakage 3
    out.append(f"ex 3: bypass {100 * (9 - 3) / (420 - 3):.2f} %, of 4 m3/h: {4000 * 6 / 417:.0f} L/h")
    rho, mu = water(15)
    out += [f"q1: resin {30 * 200 / 50:.0f} L, salt {30 * 200 / 50 * .12:.1f} kg",
            f"q2: 4 m3/h at 10 m/h: d {math.sqrt(.4 * 4 / math.pi):.3f} m; 0.75 m: {4 / (math.pi / 4 * .75 ** 2):.1f} m/h; "
            f"backwash at 45 m/h {45 * math.pi / 4 * .75 ** 2:.1f} m3/h, {45 * math.pi / 4 * .75 ** 2 / 6:.2f} m3",
            f"q3: mixing for 40 mg/L: share {100 * (40 - 5) / (268.38 - 5):.1f} %",
            f"q4: chlorine 0.8, 2.5 m3/h: {3 * .8 * 2.5:.1f} g/h, {3 * .8 * 2.5 / 100 * 1000:.0f} mL/h; least "
            f"{smbs_ratio() * .8 * 2.5:.2f} g/h",
            f"q5: k 0.004, 0.5 -> {.5 * remaining(.004, 5.075):.3f} after one bed, {.5 * remaining(.004, 10.15):.3f} after two; "
            f"Kabul {.5 * remaining(.004, 4.35):.3f}, {.5 * remaining(.004, 8.7):.3f}",
            f"q6: seawater-like 0.6 eq/L: K q/c {selectivity() * 2 / .6:.1f}, y at x .2 {resin_calcium(.2, .6):.2f}; "
            f"at 0.01 {resin_calcium(.2, .01):.2f}",
            f"q8: Kabul one regeneration a day: 500 L, salt {plant('_kabul')['salt']:.1f} kg/d",
            f"q9: Herat hardness 340: regenerations {plant()['regenerations'] * 340 / 268.38:.2f}, salt "
            f"{plant()['salt'] * 340 / 268.38:.1f}, meter {run_volume(50, 300, 340):.1f} m3"]
    report("examples", out)


def main():
    lim = selection()
    filters()
    exchange()
    softener()
    leaks()
    carbon()
    dosing()
    whole()
    examples()
    src = "companion/ch27/ch27_results.py"
    rec = lambda v, u, n: dict(value=v, unit=u, note=n, tag="computed", source=src, retrieved="2026-12-25")  # noqa: E731
    publish("ch27", {
        "feed_hardness_at_calcite_saturation": rec(round(lim[""], 2), "mg/L as CaCO3",
                                                   "hardness of softened water at which the concentrate is just saturated with calcite, Herat, 25 C, second pass stopped"),
        "feed_hardness_at_calcite_saturation_kabul": rec(round(lim["_kabul"], 2), "mg/L as CaCO3", "the same for Kabul"),
        "bisulfite_per_chlorine": rec(round(smbs_ratio(), 4), "g/g", "sodium metabisulfite that reduces 1 g of chlorine, stoichiometric"),
        "carbon_volume_for_both_sites": rec(340, "L", "proposed carbon volume that keeps 10 min in Herat and Kabul; not in the project numbers"),
        "salt_stoichiometric": rec(round(salt_min(), 4), "g/g", "NaCl per CaCO3 exchanged, smallest amount")})


if __name__ == "__main__":
    main()
