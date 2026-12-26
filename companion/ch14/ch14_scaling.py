"""Chapter 14: how far the water may be concentrated: silica, gypsum, calcite.

    python companion/ch14/ch14_scaling.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from ch14_balance import save  # noqa: E402
import ch14_projection as P  # noqa: E402
from ch14_film import DIFF, DIFF_SI, beta_film  # noqa: E402

CA, SO4, HCO3, SIO2 = 40.08, 96.06, 61.02, 60.08      # g/mol, recalled


def silica_solubility(T):
    """Amorphous silica, mg/L SiO2, neutral water: log K = -0.26 - 731/T (phreeqc.dat)."""
    return 10 ** (-0.26 - 731 / (T + 273.15)) * SIO2 * 1000


def davies(z, I, a=0.509):
    s = math.sqrt(I)
    return 10 ** (-a * z * z * (s / (1 + s) - .3 * I))


def log_ksp_gypsum(T=25):
    t = T + 273.15
    return 72.244 - 1.474e-2 * t - 4040 / t - 23.7823 * math.log10(t)


def last_beta(Y, T, Qp=12.0, film=None):
    """Factor of the last element: the maker's rule, or the film model with this diffusivity."""
    e = P.project(Qp, Y, 1000, T)[1][-1][1][-1]
    return e["beta"] if film is None else beta_film(e["qf"] - e["qp"] / 2, e["J"], T, film)[0]


def highest_recovery(cf_silica, limit, T, Qp=12.0, film=None):
    """Recovery at which beta(last element) c_f/(1-Y) equals the solubility."""
    def over(Y):
        return last_beta(Y, T, Qp, film) * cf_silica / (1 - Y) - limit
    return P.root(over, .5, .9, 1e-7)


def main():
    rows = ["T (C)  silica solubility (mg/L)", *[f"{T:3d} {silica_solubility(T):8.1f}" for T in (5, 10, 15, 20, 25, 30)]]
    rows += ["", "Y     T   beta last  bulk SiO2  wall SiO2  solubility  ratio"]
    for Y in (.75, .85):
        for T in (15, 25):
            b = P.project(12, Y, 1000, T)[1][-1][1][-1]["beta"]
            w = b * 20 / (1 - Y)
            rows.append(f"{Y:.2f} {T:4d} {b:8.4f} {20 / (1 - Y):9.1f} {w:9.1f} {silica_solubility(T):9.1f} {w / silica_solubility(T):9.3f}")
    for c, T, lim, name in ((20, 15, silica_solubility(15), "equation"), (20, 25, silica_solubility(25), "equation"),
                            (20, 15, 106, "chart"), (22, 15, silica_solubility(15), "equation"),
                            (25, 15, silica_solubility(15), "equation"), (20, 5, silica_solubility(5), "equation")):
        Y = highest_recovery(c, lim, T)
        b = P.project(12, Y, 1000, T)[1][-1][1][-1]["beta"]
        rows.append(f"feed silica {c}, {T} C, limit {lim:.1f} ({name}): Y max {Y:.4f}, beta {b:.4f}, concentrate {12 / Y - 12:.2f}")
    rows += ["", "film model in the last element, silica 20 mg/L"]
    for name, D in (("NaCl", DIFF), ("silica", DIFF_SI)):
        for T in (15, 25):
            Y = highest_recovery(20, silica_solubility(T), T, film=D)
            rows.append(f"D of {name}, {T} C: Y max {Y:.4f}, beta {last_beta(Y, T, film=D):.3f}, concentrate {12 / Y - 12:.2f}; wall at "
                        + ", ".join(f"{y:.2f}: {last_beta(y, T, film=D) * 20 / (1 - y):.1f}" for y in (.70, .75, .85)))
    rows.append(f"film (silica) and chart solubility 106, 15 C: Y max {highest_recovery(20, 106, 15, film=DIFF_SI):.4f}")
    rows.append(f"70 %: feed {12 / .7:.2f}, extra raw water {12 / .7 - 16:.2f} m3/h; solubility needed at 85 %: {1.0776 * 20 / .15:.0f},"
                f" reached at {731 / (-.26 - math.log10(1.0776 * 20 / .15 / SIO2 / 1000)) - 273.15:.1f} C")
    rows.append(f"flow limit, permeate 12 and concentrate 3.0 m3/h: Y = {12 / 15:.3f}")
    # raw hard water, 25 C: Ca 80, SO4 192, HCO3 244 mg/L, pH 7.6, ionic strength 0.012
    ca, so4, hco3, pH, I = 80 / CA / 1000, 192 / SO4 / 1000, 244 / HCO3 / 1000, 7.6, .012
    rows += ["", f"hard water: Ca {ca * 1e3:.3f}, SO4 {so4 * 1e3:.3f}, HCO3 {hco3 * 1e3:.3f} mmol/L; log Ksp gypsum {log_ksp_gypsum():.3f}"]
    k2, kc = -10.329, -67.87 - 5.1813e-2 * 298.15 + 30.25746 * math.log10(298.15)
    rows.append(f"log Ksp calcite {kc:.3f}; log K2 {k2}")
    for cf in (1, 2, 4, 5, 20 / 3):
        i = I * cf
        g1, g2 = davies(1, i), davies(2, i)
        s = ca * so4 * cf ** 2 * g2 ** 2 / 10 ** log_ksp_gypsum()
        ph = pH + math.log10(cf)
        si = ph + math.log10(ca * cf * g2) + math.log10(hco3 * cf * g1) + k2 - kc
        rows.append(f"CF {cf:5.2f}: g1 {g1:.3f} g2 {g2:.3f}  gypsum ratio {s:.3f}  pH {ph:.2f} (feed: activity)  SI calcite {si:+.2f}")
    s1 = pH + math.log10(ca * davies(2, I)) + math.log10(hco3 * davies(1, I)) + k2 - kc
    rows += [f"3 log CF at 4: {3 * math.log10(4):.3f}; softened to Ca 2 mg/L: change {math.log10(2 / 80):.2f}",
             f"SI feed {s1:+.2f}; plain estimate at 4: {s1 + 3 * math.log10(4):+.2f}; softened at 4: {s1 + 3 * math.log10(4) + math.log10(2 / 80):+.2f}"]
    save(__file__, "scaling", rows)
    data = os.path.join(HERE, "..", "..", "diagrams", "data")
    with open(os.path.join(data, "ch14-silica.csv"), "w", newline="\n") as fh:
        fh.write("Y,wall,film\n")
        for i in range(0, 27):
            Y = .60 + .01 * i
            wall = [last_beta(Y, 15, film=D) * 20 / (1 - Y) for D in (None, DIFF_SI)]
            fh.write(f"{100 * Y:.0f},{wall[0]:.2f},{wall[1]:.2f}\n")


if __name__ == "__main__":
    main()
