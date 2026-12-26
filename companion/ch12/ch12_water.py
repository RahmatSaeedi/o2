"""Chapter 12: composition of a water, ion balance, conductivity, carbonate system,
saturation indices. Hand route (no ion pairs) and fuller route (with ion pairs).

    python companion/ch12/ch12_water.py

Equilibrium constants: Ball and others (1987) for calcite, K1, K2, CaHCO3+; the USGS file
phreeqc.dat for K_H, the other minerals and ion pairs, pK_w and diffusion coefficients.
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, publish, write_output  # noqa: E402

R, F = constant("gas_constant"), constant("faraday_constant")
# ion: molar mass g/mol, charge, diffusion coefficient at 25 C in 1e-9 m2/s
IONS = {"Ca": (40.08, 2, .792), "Mg": (24.312, 2, .705), "Na": (22.9898, 1, 1.33),
        "K": (39.102, 1, 1.96), "Sr": (87.62, 2, .794), "Ba": (137.34, 2, .848),
        "HCO3": (61.017, -1, 1.18), "SO4": (96.064, -2, 1.07), "Cl": (35.453, -1, 2.033),
        "NO3": (62.005, -1, 1.90), "F": (18.9984, -1, 1.46)}
M_CACO3, M_SIO2, M_CO2 = 100.09, 60.084, 44.01
LAMBDA_H, LAMBDA_OH = 9.31, 5.27          # diffusion coefficients, 1e-9 m2/s

# invented well water of the chapter, mg/L; silica as SiO2, bicarbonate from alkalinity
WELL = {"Ca": 92., "Mg": 34., "Na": 98., "K": 4., "HCO3": 312., "SO4": 158., "Cl": 108.,
        "NO3": 26., "F": .6}
WELL_SILICA, WELL_BARIUM, PH_FIELD, PH_LAB, EC_MEASURED = 24., .04, 6.8, 7.9, 1100.
# six real analyses, Hem (1985), tables 20 (no 1), 13 (no 2), 12 (no 4), 15 (no 2), 19 (no 2), 13 (no 3)
REAL = {
    "Waukesha": ({"Ca": 60, "Mg": 31, "Sr": 52, "Na": 12, "K": 4., "HCO3": 285, "SO4": 111, "Cl": 12,
                  "F": .5, "NO3": .8}, 658),
    "Parkersburg": ({"Ca": 58, "Mg": 13, "Na": 23, "K": 2.8, "HCO3": 101, "SO4": 116, "Cl": 39,
                     "NO3": .6}, 517),
    "Table 12 no 4": ({"Ca": 32, "Mg": 12, "Na": 30, "K": 5.2, "HCO3": 220, "SO4": 11, "Cl": 7.9,
                       "F": .2, "NO3": 2.9}, 358),
    "Havasu": ({"Ca": 144, "Mg": 55, "Na": 29, "HCO3": 622, "SO4": 60, "Cl": 53, "F": .4, "NO3": .3}, 1120),
    "Maricopa": ({"Ca": 92, "Mg": 38, "Na": 110, "HCO3": 153, "SO4": 137, "Cl": 205, "F": .6, "NO3": 83}, 1320),
    "Wagon Wheel": ({"Ca": 67, "Na": 477, "K": 40, "HCO3": 1020, "SO4": 169, "Cl": 206, "F": 6.8, "NO3": 1.8}, 2430),
}


# [start: balance]
def millimoles(mg):
    """mmol/L of every ion from mg/L."""
    return {i: c / IONS[i][0] for i, c in mg.items()}


def balance(mg):
    """Sum of cations and of anions in meq/L, and the balance error in per cent."""
    eq = {i: n * IONS[i][1] for i, n in millimoles(mg).items()}
    cations = sum(v for v in eq.values() if v > 0)
    anions = -sum(v for v in eq.values() if v < 0)
    return cations, anions, 100 * (cations - anions) / (cations + anions)
# [end: balance]


def ionic_strength(mmol):
    """mol/L; mmol is {ion: mmol/L}."""
    return .5e-3 * sum(n * IONS[i][1] ** 2 for i, n in mmol.items())


def log_gamma(z, ionic, A=.509):
    """Davies equation, log10 of the activity coefficient of an ion with charge z."""
    s = math.sqrt(ionic)
    return -A * z * z * (s / (1 + s) - .3 * ionic)


def debye_a(t):
    """A of the Debye-Hueckel law; dielectric constant and density of water: recalled fits."""
    T = t + 273.15
    eps = 2727.586 + .6224107 * T - 466.9151 * math.log(T) - 52000.87 / T
    rho = 1 - (t - 3.9863) ** 2 * (t + 288.9414) / (508929.2 * (t + 68.12963)) + .011445 * math.exp(-374.3 / t)
    return 1.82483e6 * math.sqrt(rho) / (eps * T) ** 1.5


def equivalent_conductivity(ion, t=25.):
    """Limiting conductivity per equivalent, S cm2/mol = uS/cm per meq/L: |z| F^2 D/(R T)."""
    _, z, D = IONS[ion]
    return abs(z) * F * F * D * 1e-9 / (R * (t + 273.15)) * 1e4


def conductivity(mg):
    """(ideal, corrected) conductivity at 25 C in uS/cm."""
    n = millimoles(mg)
    ideal = sum(equivalent_conductivity(i) * abs(IONS[i][1]) * v for i, v in n.items())
    return ideal, ideal * 10 ** (2 * log_gamma(1, ionic_strength(n)))


# [start: constants]
def pk(name, t):
    """-log10 of an equilibrium constant at t (C)."""
    T = t + 273.15
    lg = math.log10(T)
    return {
        "calcite": 171.9065 + .077993 * T - 2839.319 / T - 71.595 * lg,
        "K1": 356.3094 + .06091964 * T - 21834.37 / T - 126.8339 * lg + 1684915 / T ** 2,
        "K2": 107.8871 + .03252849 * T - 5151.79 / T - 38.92561 * lg + 563713.9 / T ** 2,
        "KH": -(10.5624 - 2.3547e-2 * T - 3972.8 / T + 5.8746e5 / T ** 2 + 1.9194e-5 * T ** 2),
        "Kw": -(293.29227 + .1360833 * T - 10576.913 / T - 123.73158 * lg - 6.996455e-5 * T ** 2),
        "gypsum": -(72.244 - 1.474e-2 * T - 4040 / T - 23.7823 * lg),
        "barite": -(-49.595 - 3.913e-2 * T - 1530 / T + 22.836 * lg),
        "fluorite": -(57.313 - 3495 / T - 22.714 * lg),
        "silica": -(-.26 - 731 / T),
    }[name]
# [end: constants]


def pairs(t):
    """log10 of the formation constants of ion pairs (cation, anion, charge)."""
    T = t + 273.15
    lg = math.log10(T)
    k2 = pk("K2", t)
    return {("Ca", "CO3", 0): -1228.732 - .29944 * T + 35512.75 / T + 485.818 * lg,
            ("Ca", "HCO3", 1): 1209.12 + .31294 * T - 34765.05 / T - 478.782 * lg,
            ("Mg", "CO3", 0): .991 + .00667 * T,
            ("Mg", "HCO3", 1): 48.6721 + .03252849 * T - 2614.335 / T - 18.00263 * lg + 563713.9 / T ** 2 - k2,
            ("Ca", "SO4", 0): 1.478 + 8.29e-3 * T - 538.2 / T, ("Mg", "SO4", 0): 9.64e-3 * T - 136 / T,
            ("Na", "SO4", -1): -.304 + 4.51e-3 * T - 28.9 / T, ("Na", "HCO3", 0): -3.589 + 7.94e-3 * T + 273 / T}


# [start: carbonate]
def carbonate(alk, ph, ionic, t=25.):
    """CO2, HCO3-, CO3(2-) in mmol/L from alkalinity (meq/L) and pH, no ion pairs."""
    A = debye_a(t)
    g1, g2 = 10 ** log_gamma(1, ionic, A), 10 ** log_gamma(2, ionic, A)
    h = 10 ** -ph                                        # activity of H+
    k1, k2, kw = (10 ** -pk(n, t) for n in ("K1", "K2", "Kw"))
    ratio = k2 * g1 / (g2 * h)                           # [CO3]/[HCO3]
    hco3 = (alk - 1e3 * kw / (h * g1) + 1e3 * h / g1) / (1 + 2 * ratio)
    return hco3 * h * g1 / k1, hco3, hco3 * ratio


def ph_from(alk, total, ionic, t=25.):
    """pH from alkalinity (meq/L) and total carbon (mmol/L), by bisection."""
    lo, hi = 3., 12.
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sum(carbonate(alk, mid, ionic, t)) > total else (lo, mid)
    return lo


def saturation_ph(ca, alk, ionic, t=25.):
    """pH at which calcite is saturated, all alkalinity taken as HCO3- (mmol/L, meq/L)."""
    A = debye_a(t)
    return (pk("K2", t) - pk("calcite", t) - math.log10(ca * 1e-3) - math.log10(alk * 1e-3)
            - log_gamma(2, ionic, A) - log_gamma(1, ionic, A))
# [end: carbonate]


def index_from_co2(ca, hco3, co2, ionic, t=25.):
    """SI of calcite from Ca, HCO3 and CO2 (mmol/L): the reaction quotient of the scale reaction."""
    A = debye_a(t)
    return (pk("K1", t) - pk("K2", t) + pk("calcite", t) + math.log10(ca * 1e-3) + 2 * math.log10(hco3 * 1e-3)
            - math.log10(co2 * 1e-3) + log_gamma(2, ionic, A) + 2 * log_gamma(1, ionic, A))


def full(mg, ph=None, total=None, co2=None, t=25., silica=0., barium=0.):
    """Speciation with ion pairs. Give pH, total carbon or CO2(aq) (mmol/L). HCO3 of mg is
    the alkalinity. Returns pH, saturation indices, total carbon, CO2, conc. of free ions."""
    tot = {i: c / IONS[i][0] * 1e-3 for i, c in mg.items()}
    if barium:
        tot["Ba"] = barium / IONS["Ba"][0] * 1e-3
    alk = tot.pop("HCO3")
    K1, K2, Kw = (10 ** -pk(n, t) for n in ("K1", "K2", "Kw"))
    P = {k: 10 ** v for k, v in pairs(t).items() if k[0] in tot and k[1] in list(tot) + ["HCO3", "CO3"]}
    A = debye_a(t)

    def solve(h):
        free = dict(tot, HCO3=alk, CO3=alk * 1e-3)
        for _ in range(200):
            z = lambda i: -2 if i == "CO3" else IONS[i][1]                # noqa: E731
            ionic = .5 * sum(c * z(i) ** 2 for i, c in free.items())
            g = {0: 1., 1: 10 ** log_gamma(1, ionic, A), 2: 10 ** log_gamma(2, ionic, A)}
            p = {k: v * free[k[0]] * g[abs(z(k[0]))] * free[k[1]] * g[abs(z(k[1]))] / g[abs(k[2])]
                 for k, v in P.items()}
            new = {i: tot[i] - sum(v for k, v in p.items() if i in k[:2]) for i in tot}
            charge_c = {"HCO3": 1, "CO3": 2}
            bound = sum(v * charge_c[k[1]] for k, v in p.items() if k[1] in charge_c)
            r = K2 * g[1] / (g[2] * h)
            new["HCO3"] = (alk - bound - Kw / (h * g[1]) + h / g[1]) / (1 + 2 * r)
            new["CO3"] = new["HCO3"] * r
            step = max(abs(new[i] - free[i]) / (free[i] + 1e-30) for i in new)
            free = {i: max(1e-30, .5 * (free[i] + new[i])) for i in new}
            if step < 1e-9:
                break
        co2_ = free["HCO3"] * h * g[1] / K1
        carbon = co2_ + free["HCO3"] + free["CO3"] + sum(v for k, v in p.items() if k[1] in charge_c)
        return free, g, co2_, carbon

    if ph is None:
        lo, hi = 3., 12.
        for _ in range(32):
            ph = (lo + hi) / 2
            _, _, c2, c = solve(10 ** -ph)
            high = c * 1e3 > total if total is not None else c2 * 1e3 > co2
            lo, hi = (ph, hi) if high else (lo, ph)
    free, g, c2, carbon = solve(10 ** -ph)
    act = lambda i: free[i] * g[2 if i == "CO3" else abs(IONS[i][1])]     # noqa: E731
    si = {"calcite": math.log10(act("Ca") * act("CO3")) + pk("calcite", t)}
    if "SO4" in free:
        si["gypsum"] = math.log10(act("Ca") * act("SO4")) + pk("gypsum", t)
    if "F" in free:
        si["fluorite"] = math.log10(act("Ca") * act("F") ** 2) + pk("fluorite", t)
    if barium:
        si["barite"] = math.log10(act("Ba") * act("SO4")) + pk("barite", t)
    if silica:
        si["silica"] = math.log10(silica / M_SIO2 * 1e-3) + pk("silica", t)
    return ph, si, carbon * 1e3, c2 * 1e3, free


def precipitable(mg, total, t=25., co2=None):
    """CaCO3 (mg/L) that must form until SI = 0: closed (total carbon) or fixed CO2."""
    def index(x):                                         # x mmol/L of CaCO3 removed
        w = dict(mg, Ca=mg["Ca"] - x * IONS["Ca"][0], HCO3=mg["HCO3"] - 2 * x * IONS["HCO3"][0])
        return full(w, total=None if co2 else total - x, co2=co2, t=t)[1]["calcite"]
    if index(0) <= 0:
        return 0.
    lo, hi = 0., .49 * mg["HCO3"] / IONS["HCO3"][0]
    for _ in range(16):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if index(mid) > 0 else (lo, mid)
    return lo * M_CACO3


def report(name, lines):
    """write_output with lines folded at 78 columns."""
    out = []
    for x in lines:
        while len(x) > 78:
            cut = x.rfind(" ", 0, 78)
            out.append(x[:cut])
            x = "    " + x[cut + 1:]
        out.append(x)
    write_output(__file__, name, out)


def scaled(mg, factor):
    return {i: c * factor for i, c in mg.items()}


def save(name, head, rows):
    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data", name + ".csv")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n", encoding="utf-8") as fh:
        csv.writer(fh, lineterminator="\n").writerows([head] + rows)


AIR_CO2 = 420e-6                 # mole fraction of CO2 in air: assumed


def main():
    n = millimoles(WELL)
    ionic = ionic_strength(n)
    cat, an, err = balance(WELL)
    lines = ["ion      mg/L   mmol/L    meq/L"]
    lines += [f"{i:5s} {WELL[i]:7.1f} {n[i]:8.3f} {n[i] * IONS[i][1]:8.3f}" for i in WELL]
    lines += [f"cations {cat:.3f}  anions {an:.3f} meq/L  error {err:.2f} %"]
    for text, change in (("sulfate typed 15.8", {"SO4": 15.8}), ("Ca as CaCO3 read as Ca", {"Ca": 92 * M_CACO3 / 40.08}),
                         ("nitrate left out", {"NO3": 0.}), ("Ca 82, SO4 134 (both 10 to 15 % low)", {"Ca": 82., "SO4": 134.})):
        c, a, e = balance(dict(WELL, **change))
        lines.append(f"{text}: {c:.2f} {a:.2f} {e:.1f} %")
    lines.append(f"92 mg/L Ca as CaCO3: {92 * M_CACO3 / 40.08:.1f}; HCO3 as CaCO3: {n['HCO3'] * M_CACO3 / 2:.1f}")
    report("a_balance", lines)

    ideal, real = conductivity(WELL)
    tds = sum(WELL.values()) + WELL_SILICA
    dry = tds - WELL["HCO3"] * (1 - .5 * 60.009 / 61.017)
    lines = ["ion   D(1e-9 m2/s)  lambda (uS/cm per meq/L)  part of ideal"]
    lines += [f"{i:5s} {IONS[i][2]:8.3f} {equivalent_conductivity(i):10.2f} "
              f"{equivalent_conductivity(i) * n[i] * abs(IONS[i][1]):10.1f}" for i in WELL]
    lh, loh = (F * F * d * 1e-9 / (R * 298.15) * 1e4 for d in (LAMBDA_H, LAMBDA_OH))
    pure = 1e3 * 10 ** (-pk("Kw", 25) / 2) * (lh + loh)
    drift = F * 1.33e-9 / (R * 298.15) * 100
    lines += [f"H {lh:.1f} OH {loh:.1f}; pure water {pure:.4f} uS/cm = {1 / pure:.2f} Mohm cm",
              f"Na in 100 V/m: {drift * 1e6:.2f} um/s; F2/RT = {F * F / (R * 298.15) * 1e-5:.3f}e9",
              f"I = {ionic:.5f} mol/L, factor {real / ideal:.4f}",
              f"ideal {ideal:.0f}, corrected {real:.0f}, measured {EC_MEASURED:.0f}, diff {100 * (real / EC_MEASURED - 1):.1f} %",
              f"sum of ions and silica {tds:.1f}, dry residue {dry:.1f} mg/L, ratio {dry / EC_MEASURED:.3f}",
              f"with SO4 15.8 instead of 158: {conductivity(dict(WELL, SO4=15.8))[1]:.0f}",
              f"with Ca 82 and SO4 134: {conductivity(dict(WELL, Ca=82., SO4=134.))[1]:.0f}",
              f"at 15 C the meter without correction reads {EC_MEASURED * (1 + .02 * (15 - 25)):.0f}"]
    for name, (w, k) in REAL.items():
        i0, i1 = conductivity(w)
        c, a, e = balance(w)
        lines.append(f"{name}: {c:.2f}/{a:.2f} meq/L {e:.1f} %, I {ionic_strength(millimoles(w)):.4f}, ideal {i0:.0f}, "
                     f"corr {i1:.0f}, meas {k}, {100 * (i1 / k - 1):+.1f} %")
    kcl = conductivity({"K": 391.02, "Cl": 354.53})
    lines.append(f"KCl 0.01 mol/L: ideal {kcl[0]:.0f}, corr {kcl[1]:.0f}; straight line of Hem 1400: {100 * (kcl[1] / 1400 - 1):+.0f} %")
    report("b_conductivity", lines)

    lines = [f"at {t:3d} C: " + " ".join(f"{k} {pk(k, t):.3f}" for k in ("K1", "K2", "Kw", "KH", "calcite")) for t in (10, 18, 25, 60, 80)]
    lines += [f"at {t:3d} C: K1 - K2 + calcite = {pk('K1', t) - pk('K2', t) + pk('calcite', t):.3f}" for t in (10, 18, 25, 60, 80)]
    lines += ["ion pairs, log10 K at 25 C: " + " ".join(f"{a}{b} {v:.2f}" for (a, b, _), v in pairs(25).items())]
    lines += [f"at {t:3d} C: " + " ".join(f"{k} {pk(k, t):.3f}" for k in ("gypsum", "barite", "fluorite", "silica")) + f" A {debye_a(t):.4f}" for t in (5, 10, 25, 60)]
    lines += [f"log gamma1 {log_gamma(1, ionic):.4f} gamma1 {10 ** log_gamma(1, ionic):.3f}; "
              f"log gamma2 {log_gamma(2, ionic):.4f} gamma2 {10 ** log_gamma(2, ionic):.3f}"]
    report("c_constants", lines)

    alk = n["HCO3"]
    lines = ["pH    CO2   HCO3    CO3  total (mmol/L)  CO2 mg/L"]
    for ph in (PH_FIELD, PH_LAB, 8.3, 9.):
        c = carbonate(alk, ph, ionic)
        lines.append(f"{ph:.1f} {c[0]:.4f} {c[1]:.4f} {c[2]:.4f} {sum(c):.4f} {c[0] * M_CO2:.2f}")
    kh = 10 ** -pk("KH", 25)
    for text, p in (("sea level", 101.325), ("half", 50.)):
        eq = kh * AIR_CO2 * p / 101.325 * 1e3
        lines.append(f"air {text}: CO2 {eq:.5f} mmol/L = {eq * M_CO2:.3f} mg/L; hand pH = "
                     f"{pk('K1', 25) + math.log10(alk / eq) + log_gamma(1, ionic):.3f}")
    c = carbonate(alk, PH_FIELD, ionic)
    lines.append(f"partial pressure of CO2 over the field water {c[0] * 1e-3 / kh * 101.325:.2f} kPa,"
                 f" {c[0] * 1e-3 / kh / AIR_CO2:.0f} times that of air")
    lines.append(f"pH of pure water in contact with air {.5 * (pk('K1', 25) + pk('KH', 25) - math.log10(AIR_CO2)):.2f}")
    acid = carbonate(alk - 1, ph_from(alk - 1, sum(c), ionic), ionic)
    lines.append(f"1 meq/L acid added to the field water: pH {ph_from(alk - 1, sum(c), ionic):.2f}, CO2 {acid[0]:.3f}")
    report("d_carbonate", lines)
    save("ch12-species", ["ph", "co2", "hco3", "co3"], [
        [f"{ph / 20:.2f}"] + [f"{x:.5f}" for x in (lambda h, a, b: (h * h / (h * h + a * h + a * b), a * h / (h * h + a * h + a * b),
                                                     a * b / (h * h + a * h + a * b)))(10 ** (-ph / 20), 10 ** -pk("K1", 25), 10 ** -pk("K2", 25))]
        for ph in range(80, 241)])

    # e: hardness and heating
    hard = (n["Ca"] + n["Mg"]) * M_CACO3
    temp = min(hard, alk / 2 * M_CACO3)
    lines = [f"hardness {hard:.1f} mg/L CaCO3 (Ca {n['Ca'] * M_CACO3:.1f}, Mg {n['Mg'] * M_CACO3:.1f}), carbonate {temp:.1f}, other {hard - temp:.1f}",
             f"most CaCO3 from Ca+2HCO3: Ca {n['Ca']:.3f} mmol, HCO3/2 {alk / 2:.3f} mmol -> {min(n['Ca'], alk / 2) * M_CACO3:.0f} mg/L",
             f"CO2 released: {n['Ca']:.3f} mmol/L = {n['Ca'] * M_CO2:.0f} mg/L; all alkalinity to OH: {alk * M_CO2:.0f} mg/L",
             f"with the dissolved CO2 of the feed: {(alk + carbonate(alk, PH_FIELD, ionic)[0]) * M_CO2:.0f} mg/kg = "
             f"{(alk + carbonate(alk, PH_FIELD, ionic)[0]) * R * 273.15 / 101.325:.0f} mL/kg",
             f"after a softener (Ca, Mg -> Na): Na {WELL['Na'] + 2 * (n['Ca'] + n['Mg']) * IONS['Na'][0]:.0f} mg/L"]
    report("e_hardness", lines)

    # f: saturation
    phs = saturation_ph(n["Ca"], alk, ionic)
    lines = [f"pHs hand {phs:.3f}: SI field {PH_FIELD - phs:+.3f}, lab {PH_LAB - phs:+.3f}"]
    f_field = full(WELL, ph=PH_FIELD, silica=WELL_SILICA, barium=WELL_BARIUM)
    f_lab = full(WELL, ph=PH_LAB)
    lines.append(f"with ion pairs: field {f_field[1]['calcite']:+.3f}, lab {f_lab[1]['calcite']:+.3f}; free Ca {1e5 * f_field[4]['Ca'] / n['Ca']:.0f} %")
    kh = 10 ** -pk("KH", 25)
    air = full(WELL, co2=kh * AIR_CO2 * 1e3)
    lines.append(f"in equilibrium with air: pH {air[0]:.2f}, SI {air[1]['calcite']:+.2f}; hand SI {pk('K1', 25) + math.log10(alk / (kh * AIR_CO2 * 1e3)) + log_gamma(1, ionic) - phs:+.2f}")
    lines += [f"grams of CaCO3 per m3 until SI = 0: field {precipitable(WELL, f_field[2]):.1f}, lab {precipitable(WELL, f_lab[2]):.1f}",
              f"  at fixed CO2 of air {precipitable(WELL, None, co2=kh * AIR_CO2 * 1e3):.1f}"]
    lines.append("heating the field water, no gas escapes: t, pH, SI, g/m3")
    rows = []
    for t in (10, 18, 25, 40, 60, 80):
        w = full(WELL, total=f_field[2], t=t)
        rows.append([t, f"{w[0]:.3f}", f"{w[1]['calcite']:.3f}"])
        lines.append(f"  {t:3d} {w[0]:.2f} {w[1]['calcite']:+.2f} {precipitable(WELL, f_field[2], t=t):.1f}")
    alone = full(WELL, ph=f_field[0], t=60)[1]["calcite"]
    lines.append(f"  60 C at constant pH: {alone:+.2f}")
    co2_field, hco3_field, _ = carbonate(alk, PH_FIELD, ionic)
    lines.append("hand rule from Ca, HCO3 and CO2: " + ", ".join(
        f"{t} C {index_from_co2(n['Ca'], hco3_field, co2_field, ionic, t):+.2f}" for t in (25, 60, 80)))
    cold = saturation_ph(n["Ca"], alk, ionic, 18)
    lines.append(f"if pH 6.80 were read at 18 C: pHs {cold:.2f}, hand {PH_FIELD - cold:+.2f}, with ion pairs {full(WELL, ph=PH_FIELD, t=18)[1]['calcite']:+.2f}")
    lo, hi = 0., n["Ca"]
    for _ in range(50):
        x = (lo + hi) / 2
        lo, hi = (x, hi) if index_from_co2(n["Ca"] - x, alk - 2 * x, kh * AIR_CO2 * 1e3, ionic) > 0 else (lo, x)
    lines.append(f"grams in contact with air by the hand rule: {lo:.2f} mmol/L = {lo * M_CACO3:.0f} g/m3")
    r = .1                                                # litres of air over one litre of water, bottle closed
    left = co2_field / (1 + r / (kh * .0820574 * 298.15))
    lines.append(f"closed bottle, air 10 % of the water volume: pH {PH_FIELD + math.log10(co2_field / left):.2f}")
    lines.append("concentrated n times, CO2 unchanged: n, pH, I, SI calcite, gypsum, barite, fluorite, silica")
    curves = []
    for k in [1 + .25 * j for j in range(0, 17)]:
        w = full(scaled(WELL, k), co2=f_field[3], silica=WELL_SILICA * k, barium=WELL_BARIUM * k)
        s = w[1]
        curves.append([f"{k:.2f}"] + [f"{s[m]:.4f}" for m in ("calcite", "gypsum", "barite", "fluorite", "silica")])
        if round(k, 2) in (1., 2., 3., 4., 5.):
            lines.append(f"  {k:.0f} {w[0]:.2f} {ionic_strength(millimoles(scaled(WELL, k))):.4f} " + " ".join(f"{s[m]:+.2f}" for m in ("calcite", "gypsum", "barite", "fluorite", "silica")))
    i4 = ionic_strength(millimoles(scaled(WELL, 4)))
    lines.append(f"hand rule: 3 log 4 = {3 * math.log10(4):.3f}; activity terms {log_gamma(2, i4) + 2 * log_gamma(1, i4) - log_gamma(2, ionic) - 2 * log_gamma(1, ionic):+.3f}")
    lines.append(f"hand SI at 4 times {PH_FIELD - phs + 3 * math.log10(4) + log_gamma(2, i4) + 2 * log_gamma(1, i4) - log_gamma(2, ionic) - 2 * log_gamma(1, ionic):+.2f}")
    i3 = ionic_strength(millimoles(scaled(WELL, 3)))
    step = 3 * math.log10(3) + log_gamma(2, i3) + 2 * log_gamma(1, i3) - log_gamma(2, ionic) - 2 * log_gamma(1, ionic)
    lines.append(f"n = 3: 3 log 3 = {3 * math.log10(3):.3f}, I {i3:.4f}, log g1 {log_gamma(1, i3):.4f}, log g2 {log_gamma(2, i3):.4f}, "
                 f"change {step:+.2f}; calcite {PH_FIELD - phs + step:+.2f}, fluorite {f_field[1]['fluorite'] + step:+.2f}")
    report("f_saturation", lines)
    save("ch12-heating", ["t", "ph", "si"], rows)
    save("ch12-concentrate", ["n", "calcite", "gypsum", "barite", "fluorite", "silica"], curves)
    save("ch12-ph-si", ["ph", "si"], [[f"{x / 10:.1f}", f"{x / 10 - phs:.4f}"] for x in range(64, 89)])

    # g: silica
    s25 = 10 ** -pk("silica", 25) * M_SIO2 * 1e3
    lines = ["t   solubility of amorphous silica mg/L (neutral)  n for 24 mg/L"]
    rows = []
    for t in range(0, 101, 5):
        s = 10 ** -pk("silica", t) * M_SIO2 * 1e3
        rows.append([t, f"{s:.2f}"])
        if t in (5, 10, 15, 25, 40, 60, 100):
            lines.append(f"{t:3d} {s:7.1f} {s / WELL_SILICA:6.2f}")
    pks = 302.3724 + .050698 * 298.15 - 15669.69 / 298.15 - 108.18466 * math.log10(298.15) + 1119669 / 298.15 ** 2
    lines += [f"pK of silicic acid at 25 C {pks:.2f}"] + [f"pH {p}: factor {1 + 10 ** (p - pks):.3f}, {s25 * (1 + 10 ** (p - pks)):.0f} mg/L" for p in (7, 8, 9, 9.5, 10)]
    lines.append(f"share of 24 mg/L that is an ion at pH 7.9: {100 / (1 + 10 ** (pks - 7.9)):.2f} %; "
                 f"dry residue 24 g per m3, {24 / 730 * 100:.1f} % of 730 mg/L")
    report("g_silica", lines)
    save("ch12-silica", ["t", "s"], rows)

    publish("ch12", {
        "saturation_index_field": {"value": round(PH_FIELD - phs, 3), "unit": "", "note": "teaching well water at its field pH; hand route, 25 C",
                                   "tag": "computed", "source": "companion/ch12/ch12_water.py", "retrieved": "2026-12-25"},
        "saturation_index_lab": {"value": round(PH_LAB - phs, 3), "unit": "", "note": "the same water at the pH of the laboratory; hand route, 25 C",
                                 "tag": "computed", "source": "companion/ch12/ch12_water.py", "retrieved": "2026-12-25"},
        "amorphous_silica_solubility_25C": {"value": round(s25, 1), "unit": "mg/L as SiO2", "note": "neutral water, 25 C",
                                            "tag": "computed", "source": "companion/ch12/ch12_water.py with the constant of phreeqc.dat", "retrieved": "2026-12-25"}})


if __name__ == "__main__":
    main()
