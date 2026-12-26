"""Chapter 11, lessons a to d: temperature of a steam-air mixture, the air layer at a
condensing surface, dilution by vacuum pulses, leak and gas carried by the steam.

    python companion/ch11/ch11_mixture.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, write_output  # noqa: E402
from steam import p_sat, saturated, t_sat    # noqa: E402

R = constant("gas_constant")
MW = constant("molar_mass_water") / 1000          # kg/mol
ATM = constant("standard_atmosphere_pressure")
D_A = constant("diffusivity_water_air_coefficient")
D_S = constant("diffusivity_water_air_exponent")
T_EXP = 134.0                                     # C, exposure (assumed cycle)
P_EXP = p_sat(T_EXP)                              # kPa absolute
P_VAC, P_STEAM = 10.0, 100.0                      # kPa absolute, assumed cycle
V_CH = 0.300                                      # m3, assumed chamber


# [start: mixture]
def mixture_temperature(P, ya):
    """Temperature (C) of saturated steam in a mixture at total pressure P (kPa)
    with mole fraction ya of air: the saturation temperature at the partial
    pressure of the steam."""
    return t_sat((1 - ya) * P)


def air_after_pulses(n, p_vac, p_steam, p_exp):
    """Mole fraction of air at the exposure pressure after n vacuum pulses."""
    return (p_vac / p_steam) ** (n - 1) * p_vac / p_exp
# [end: mixture]


def air_after_flushes(k, p_low, p_high, p_exp, p_start=ATM):
    """Mole fraction of air at p_exp after k times fill to p_high and vent to p_low, then the
    last fill. The chamber starts full of air at p_start and is never evacuated."""
    return p_start / p_exp * (p_low / p_high) ** k


def air_for_depression(P, dT):
    """Mole fraction of air that lowers the saturation temperature by dT."""
    return 1 - p_sat(t_sat(P) - dT) / P


def diffusivity(T_C, P):
    """Water vapour in air, m2/s; T in C, P in kPa absolute."""
    return D_A * (T_C + 273.15) ** D_S / (P / ATM) * 1e-4


def condensation_flux(P, ya, Tw, delta, hf):
    """Heat flux (kW/m2) through a stagnant gas layer and a condensate film.
    Unknown: air fraction yi at the liquid surface. Bisection on yi."""
    T = mixture_temperature(P, ya)
    c = P * 1000 / (R * (T + 273.15))
    k = c * diffusivity(T, P) / delta * MW * saturated(p=P).hfg     # kW/m2

    def gap(yi):
        return k * math.log(yi / ya) - hf * (mixture_temperature(P, yi) - Tw)
    lo, hi = ya, 1 - p_sat(Tw) / P
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid) < 0 else (lo, mid)
    return k * math.log(lo / ya), lo, k


def air_from_leak(rate, minutes, P):
    """Mole fraction of air at P after a pressure rise rate*minutes (kPa/min)."""
    return rate * minutes / P


def gas_in_steam(ml_per_100):
    """Mole fraction of gas in steam that leaves this volume of gas (at 20 C, 1 atm)
    per 100 mL of condensate (taken as 100 g)."""
    n_gas = ATM * 1000 * ml_per_100 * 1e-6 / (R * 293.15)
    return n_gas / (n_gas + 0.1 / MW), n_gas


def main() -> None:
    lines = [f"P_sat(134) = {P_EXP:.2f} kPa; P_sat(132) = {p_sat(132):.2f}; P_sat(121.1) = {p_sat(121.1):.2f}",
             f"air fraction for 1 K: {air_for_depression(P_EXP, 1):.4f}, for 2 K: {air_for_depression(P_EXP, 2):.4f}",
             "air fraction   steam kPa   T (C)   depression (K)   lethal rate ratio"]
    for y in (0, .01, .033, .05, .1, .2, .3, .5):
        t = mixture_temperature(P_EXP, y)
        lines.append(f"{y:8.3f} {(1 - y) * P_EXP:12.1f} {t:9.2f} {T_EXP - t:10.2f} {10 ** ((t - T_EXP) / 10):14.2f}")
    s = saturated(t=T_EXP)
    slope = s.hfg * MW * 1000 / (R * (T_EXP + 273.15) ** 2)
    lines += [f"slope d ln P/dT = {slope:.5f} 1/K; so 1 % air lowers T by {0.01 / slope:.3f} K",
              f"hfg {s.hfg:.1f} kJ/kg, vg {s.vg:.4f} m3/kg, ideal-gas vg {R * 407.15 / (P_EXP * 1000 * MW):.4f}",
              f"air at 20 C, total {P_EXP:.0f} kPa: steam share at most {p_sat(20) / P_EXP:.4f}"]
    write_output(__file__, "mixture", lines)

    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data", "ch11-mixture.csv")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("y,t\n" + "".join(f"{i / 2:.1f},{mixture_temperature(P_EXP, i / 200):.3f}\n" for i in range(64)))

    D = diffusivity(T_EXP, P_EXP)
    lines = [f"D(134 C, {P_EXP:.0f} kPa) = {D:.3e} m2/s; D(20 C, 1 atm) = {diffusivity(20, ATM):.3e}",
             "wall 124 C, condensate film 10 kW/(m2 K)",
             "ya   delta mm   k kW/m2   q kW/m2   q/q0   yi   T surface"]
    q0 = 10 * (T_EXP - 124)
    for y in (.001, .01, .05):
        for d in (.001, .005, .02):
            q, yi, k = condensation_flux(P_EXP, y, 124, d, 10)
            lines.append(f"{y:5.3f} {d * 1000:6.0f} {k:9.2f} {q:9.2f} {q / q0:7.3f} {yi:7.3f}"
                         f" {mixture_temperature(P_EXP, yi):8.2f}")
    w = .005                                   # mass fraction quoted in the literature
    ym = w / 28.96 / (w / 28.96 + (1 - w) / 18.015)
    q, yi, k = condensation_flux(P_EXP, ym, 124, .005, 10)
    lines.append(f"air mass fraction 0.005 = mole fraction {ym:.5f}; 5 mm: q/q0 = {q / q0:.3f}")
    lines.append("1 % air, 5 mm, other wall temperatures: q/q0")
    lines += [f"  wall {Tw} C: {condensation_flux(P_EXP, .01, Tw, .005, 10)[0] / (10 * (T_EXP - Tw)):.3f}"
              for Tw in (60, 100, 124)]
    write_output(__file__, "film", lines)

    lines = [f"vacuum {P_VAC:.0f}, steam {P_STEAM:.0f}, exposure {P_EXP:.1f} kPa absolute",
             "pulses   air fraction   air partial pressure Pa"]
    for n in range(1, 6):
        y = air_after_pulses(n, P_VAC, P_STEAM, P_EXP)
        lines.append(f"{n:4d} {y:14.3e} {y * P_EXP * 1000:12.3f}")
    lines.append("air fraction after 1, 2, 3, 4 pulses at other depths (kPa):")
    for pv in (5, 7, 10, 13, 20):
        lines.append(f"{pv:4d} " + " ".join(f"{air_after_pulses(n, pv, P_STEAM, P_EXP):10.2e}" for n in (1, 2, 3, 4)))
    lines.append(f"steam flush pulses 200 to 110 kPa, then {P_EXP:.0f}: k, fraction")
    lines += [f"{k:4d} {air_after_flushes(k, 110, 200, P_EXP):.3e}" for k in (1, 4, 9, 10, 11)]
    lines.append("measured test (Tessarolo and Mase 2025): (pv/80)^3 (pv/308), kPa")
    base = (13 / 80) ** 3 * 13 / 308
    for pv in (7, 10, 13, 18, 20):
        f = (pv / 80) ** 3 * pv / 308
        lines.append(f"{pv:4d} {f:.3e}  ratio to 13 kPa: {f / base:.3f}")
    lines.append(f"18 to 20 kPa: ratio {(20 / 18) ** 4:.3f}")
    write_output(__file__, "pulses", lines)

    lim = constant("leak_test_limit_10min") / 10
    yg, ng = gas_in_steam(constant("steam_ncg_limit_ml_per_100ml"))
    lines = [f"leak limit {lim:.2f} kPa/min; 1 min after the last vacuum:"
             f" y = {air_from_leak(lim, 1, P_EXP):.3e}",
             f"leak flow into {V_CH * 1000:.0f} L: {lim * V_CH * 1e6 / ATM:.0f} mL/min at 1 atm",
             f"3.5 mL per 100 mL condensate = {ng:.3e} mol gas ",
             f"  in {0.1 / MW:.3f} mol water: y = {yg:.3e}"]
    write_output(__file__, "floor", lines)


if __name__ == "__main__":
    main()
