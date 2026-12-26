"""Chapter 12: particles (SDI), chlorine, iron, sampling, uncertainty, examples.

    python companion/ch12/ch12_field.py
"""
from __future__ import annotations

import math

from ch12_water import (IONS, M_CACO3, M_CO2, M_SIO2, PH_FIELD, WELL, balance, carbonate, conductivity,
                        equivalent_conductivity, ionic_strength, log_gamma, millimoles, pk, report, save,
                        saturation_ph)

M_CL2, M_N, M_FE, M_O2, M_FEOH3 = 70.906, 14.0067, 55.847, 32.0, 106.87
PK_HOCL = 7.6                       # EPA (1999), chapter 6


# [start: sdi]
def sdi(ti, tf, minutes=15.):
    """Silt density index, per cent per minute; both times in the same unit."""
    return 100 * (1 - ti / tf) / minutes


def sdi_cake(a, b, minutes=15.):
    """SDI if a cake grows on the filter: t = a V + b V^2 (a in s/L, b in s/L2)."""
    return 100 / minutes * (1 - 1 / math.sqrt(1 + 4 * b * 60 * minutes / a ** 2))
# [end: sdi]


def hocl(ph):
    return 1 / (1 + 10 ** (ph - PK_HOCL))


def index_season(t, ec, ph, ca, hco3):
    """SI of one season; ionic strength scaled from the well sheet by conductivity."""
    ionic = ionic_strength(millimoles(WELL)) * ec / 1100
    return ph - saturation_ph(ca / IONS["Ca"][0], hco3 / IONS["HCO3"][0], ionic, t)


def silica_limit(t):
    return 10 ** -pk("silica", t) * M_SIO2 * 1e3


SEASONS = {"winter": (12, 980, 6.9, 82, 290, 23, 2.1), "spring": (14, 760, 7.1, 66, 240, 19, 4.6),
           "summer": (22, 1180, 6.8, 98, 325, 25, 1.9), "autumn": (19, 1120, 6.8, 94, 318, 25, 2.0)}


def main():
    lines = [f"ti 20 s, tf 32 s, 15 min: {sdi(20, 32):.2f}; largest possible {sdi(0, 1):.2f};"
             f" 75 % limit {sdi(1, 4):.2f}"]
    lines += [f"a 40 s/L, b {b:4.1f} s/L2: SDI15 {sdi_cake(40, b):.2f}, tf {20 * math.sqrt(1 + 3600 * b / 1600):.1f} s" for b in (.25, .5, 1, 2, 4, 8)]
    lines += [f"b 1, ti {ti} s: SDI15 {sdi_cake(2 * ti, 1.):.2f}" for ti in (15, 20, 30)]
    report("h_sdi", lines)
    save("ch12-sdi", ["b", "s"], [[f"{b / 10:.1f}", f"{sdi_cake(40, b / 10):.4f}"] for b in range(0, 101, 2)])

    lines = [f"pH {p}: HOCl {100 * hocl(p):.1f} %" for p in (6, 6.5, 7, 7.5, 7.6, 7.9, 8, 8.5, 9)]
    lines += [f"Cl2:N by weight for NH2Cl {M_CL2 / M_N:.2f}, for 3 Cl2 : 2 NH3 {1.5 * M_CL2 / M_N:.2f}",
              f"0.5 mg/L: {200 / .5:.0f} h = {200 / .5 / 24:.0f} d and {1000 / .5:.0f} h = {1000 / .5 / 24:.0f} d; at 0.05 mg/L"
              f" {200 / .05 / 24:.0f} and {1000 / .05 / 24:.0f} d",
              f"NaOCl: 1 mg/L Cl2 = {1 / M_CL2 * 1e3:.1f} umol/L",
              f"1 mg Fe: O2 {M_O2 / 4 / M_FE:.3f} mg, Fe(OH)3 {M_FEOH3 / M_FE:.2f} mg; 10 m3/h, 1 mg/L, 24 h:"
              f" {240 * M_FEOH3 / M_FE:.0f} g"]
    report("i_chlorine", lines)
    r1, r2 = M_CL2 / M_N, 1.5 * M_CL2 / M_N
    save("ch12-breakpoint", ["dose", "left"], [["0", "0"], [f"{r1:.3f}", f"{r1:.3f}"], [f"{r2:.3f}", "0"], ["11", f"{11 - r2:.3f}"]])
    save("ch12-hocl", ["ph", "hocl"], [[f"{p / 10:.1f}", f"{100 * hocl(p / 10):.3f}"] for p in range(50, 101)])

    v = math.pi / 4 * .2 ** 2 * 60
    lines = [f"well 0.20 m, column 60 m: {v:.2f} m3, three volumes {3 * v:.2f} m3, at 6 m3/h {3 * v / 6 * 60:.0f} min",
             "season  T   EC   pH   Ca  HCO3  SiO2  SDI   SI    silica limit  ratio"]
    for name, (t, ec, ph, ca, hc, si, sd) in SEASONS.items():
        lines.append(f"{name:7s} {t} {ec:5d} {ph:.1f} {ca:4d} {hc:4d} {si:4d} {sd:5.1f} {index_season(t, ec, ph, ca, hc):+.2f}"
                     f" {silica_limit(t):7.1f} {silica_limit(t) / si:6.2f}")
    mean = [sum(v_[i] for v_ in SEASONS.values()) / 4 for i in range(7)]
    lines.append("mean sheet: " + " ".join(f"{x:.2f}" for x in mean) + f" SI {index_season(*mean[:5]):+.2f},"
                 f" ratio {silica_limit(mean[0]) / mean[5]:.2f}")
    parts = {"pH 0.10": .10, "Ca 5 %": .05 / math.log(10), "alkalinity 5 %": .05 / math.log(10), "pK2 0.02": .02, "pKsp 0.02": .02}
    u = math.sqrt(sum(x * x for x in parts.values()))
    lines += [f"{k}: {x:.3f}" for k, x in parts.items()] + [f"standard uncertainty of SI {u:.3f}, twice {2 * u:.2f}"]
    lines.append(f"duplicates 92 and 96 mg/L: relative difference {100 * 4 / 94:.1f} %")
    report("k_sampling", lines)

    # worked examples
    w = {"Ca": 150 * .4 * 40.08 / 40.036, "Mg": 60 / M_CACO3 * 24.312, "HCO3": 180 / 50.045 * 61.017, "SO4": 48., "Cl": 35.5, "NO3": 12.4}
    e = {"Ca": 150 / 50.045, "Mg": 60 / 50.045, "HCO3": 180 / 50.045, "SO4": 48 / 48.032, "Cl": 35.5 / 35.453, "NO3": 12.4 / 62.005}
    w["Ca"] = e["Ca"] / 2 * 40.08
    na = e["HCO3"] + e["SO4"] + e["Cl"] + e["NO3"] - e["Ca"] - e["Mg"]
    w["Na"] = na * 22.9898
    n = millimoles(w)
    ion = ionic_strength(n)
    lines = ["example 1, meq/L: " + " ".join(f"{k} {x:.3f}" for k, x in e.items()) + f" Na by difference {na:.3f} = {w['Na']:.1f} mg/L",
             "  mg/L " + " ".join(f"{k} {x:.1f}" for k, x in w.items()),
             f"  ideal {conductivity(w)[0]:.0f}, corrected {conductivity(w)[1]:.0f}, I {ion:.5f}, log g1 {log_gamma(1, ion):.4f} log g2 {log_gamma(2, ion):.4f}"
             f" factor {conductivity(w)[1] / conductivity(w)[0]:.3f}",
             f"  pHs {saturation_ph(n['Ca'], n['HCO3'], ion):.3f}, SI at 7.6 {7.6 - saturation_ph(n['Ca'], n['HCO3'], ion):+.2f}",
             "  terms " + " ".join(f"{k} {equivalent_conductivity(k) * abs(IONS[k][1]) * n[k]:.1f}" for k in w)]
    g = 8.314462618 * 273.15 / 101.325
    lines.append(f"example 2: alkalinity 1.00 meq/L all to OH: {M_CO2:.1f} mg CO2 per kg, {g:.1f} mL at 0 C; half (to CO3) {g / 2:.1f} mL;"
                 f" 2.5 meq/L {2.5 * M_CO2:.0f} mg/kg, {2.5 * g:.0f} mL")
    lines.append(f"  2.5 meq/L with 0.50 mmol/L of dissolved CO2: {3 * M_CO2:.0f} mg/kg, {3 * g:.0f} mL")
    lines.append(f"example 3: combined 0.90 mg/L Cl2 = {900 / M_CL2:.1f} umol/L; N {.9 * M_N / M_CL2:.3f} mg/L; exposure 0.30 mg/L:"
                 f" {200 / .3:.0f} to {1000 / .3:.0f} h = {200 / .3 / 24:.0f} to {1000 / .3 / 24:.0f} d; pH 7.9 HOCl {.3 * hocl(7.9):.2f} mg/L")
    # exercises
    x2 = {"Ca": 200., "Mg": 12., "Na": 46., "HCO3": 244., "SO4": 48., "Cl": 71.}
    c, a, err = balance(x2)
    c2, a2, err2 = balance(dict(x2, Ca=200 * 40.08 / M_CACO3))
    lines += [f"exercise 1: 24.3 mg/L Mg = {24.3 / 24.312 * 2:.2f} meq/L = {24.3 / 24.312 * M_CACO3:.0f} mg/L CaCO3",
              f"exercise 2: {c:.2f} {a:.2f} {err:.1f} %; Ca as CaCO3 = {200 * 40.08 / M_CACO3:.1f} mg/L: {c2:.2f} {a2:.2f} {err2:.1f} %",
              f"exercise 3: NaCl 5 mg/L = {5 / 58.443:.4f} mmol/L: {5 / 58.443 * (equivalent_conductivity('Na') + equivalent_conductivity('Cl')):.1f} uS/cm, factor {10 ** (2 * log_gamma(1, 5 / 58443)):.3f}",
              f"exercise 5: CO2 22 mg/L {22 / M_CO2:.3f}, HCO3 122 mg/L {122 / 61.017:.3f} mmol/L: pH {pk('K1', 25) + math.log10(122 / 61.017 / (22 / M_CO2)):.2f}",
              f"exercise 7: 10 C {silica_limit(10):.1f}; n = {silica_limit(10) / 30:.2f}, share {100 * (1 - 30 / silica_limit(10)):.0f} %;"
              f" 25 C n = {silica_limit(25) / 30:.2f}, share {100 * (1 - 30 / silica_limit(25)):.0f} %",
              f"exercise 8: {sdi(18, 24, 5):.1f} {sdi(18, 30, 10):.1f} {sdi(18, 45, 15):.1f}",
              f"exercise 9: pH 8.5 HOCl {100 * hocl(8.5):.0f} %, pH 6.5 {100 * hocl(6.5):.0f} %; 0.2 mg/L {1000 / .2 / 24:.0f} d, {200 / .2 / 24:.0f} d"]
    i10 = 10 ** -PH_FIELD
    lines.append(f"H+ activity at pH 6.8 {i10:.3e}; CO2 of {carbonate(millimoles(WELL)['HCO3'], PH_FIELD, ionic_strength(millimoles(WELL)))[0]:.3f} mmol/L")
    report("m_examples", lines)


if __name__ == "__main__":
    main()
