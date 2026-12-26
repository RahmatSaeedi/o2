"""Chapter 11: worked examples and answers of the exercises.

    python companion/ch11/ch11_examples.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import constant, write_output       # noqa: E402
from steam import p_sat, saturated, t_sat         # noqa: E402
import ch11_mixture as X                          # noqa: E402
import ch11_pack as K                             # noqa: E402

PE = X.P_EXP


def pack(mass, volume, chamber, y, ramp=240.0, t=15.0):
    """All steps of lesson e for one cotton pack."""
    eps = 1 - mass / volume / constant("density_cotton_fibre")
    Mc = K.condensate(mass, K.CP, 20)
    Vb = Mc * K.S.vg
    sink = Vb / (eps * volume) / ramp
    D = X.diffusivity(X.T_EXP, PE) / K.TAU
    Va = K.captured(y, Vb, chamber)
    w = (3 * D / sink + 2 * D * t) ** .5
    yc = Va / (eps * (2 * math.pi) ** 1.5 * w ** 3)
    T = X.mixture_temperature(PE, yc) if yc < .95 else float("nan")
    return (f"eps {eps:.3f}, Mc {Mc:.3f} kg, Vb {Vb * 1000:.0f} L, share {1 - math.exp(-Vb / chamber):.3f},\n"
            f"  sink {sink:.4f} 1/s, Va {Va * 1e6:.1f} mL, w {1000 * w:.1f} mm, yc {yc:.4f}, T {T:.2f} C").split("\n")


def p_atm(h):
    T0, G = constant("standard_atmosphere_temperature"), abs(constant("standard_atmosphere_lapse_rate"))
    G = G / 1000 if G > 1 else G
    return X.ATM * (1 - G * h / T0) ** (constant("standard_gravity") * .0289644 / X.R / G)


def main() -> None:
    lines = [f"example 1: P_sat(131) = {p_sat(131):.2f}, y = {1 - p_sat(131) / PE:.4f};"]
    lines += [f"  sensor {d:+.1f} K: y = {1 - p_sat(131 + d) / PE:.4f}" for d in (-.5, .5)]
    lines += [f"  smallest air fraction seen with 0.5 K: {X.air_for_depression(PE, .5):.4f}"]
    y = X.air_after_pulses(3, 5, 100, PE)
    lines += [f"example 2: 4 kg, 11 L, chamber 500 L, 3 pulses to 5 kPa: y = {y:.3e}"] + pack(4, .011, .5, y)
    lines += [f"  leak 0.05 kPa/min for 1 min: y = {.05 / PE:.3e}"] + pack(4, .011, .5, y + .05 / PE)
    k = math.log(1e-3 * PE / X.ATM) / math.log(110 / 200)
    lines += [f"example 3: k = {k:.2f}; " + "; ".join(f"{j} pulses: {X.air_after_flushes(j, 110, 200, PE):.2e}"
                                                       for j in (9, 10))]
    k = math.log(1e-3 * PE / 90.8) / math.log(110 / 200)
    lines += [f"  start at 90.8 kPa: k = {k:.2f}"]
    lines += [f"exercise 1: {X.mixture_temperature(230, .05):.2f} C; pure {t_sat(230):.2f}"]
    n = 1 + math.log(1e-4 * PE / 8) / math.log(8 / 120)
    lines += [f"exercise 2: n = {n:.2f}; 3 pulses {X.air_after_pulses(3, 8, 120, PE):.2e}; 4: {X.air_after_pulses(4, 8, 120, PE):.2e}"]
    lines += [f"exercise 3: (10/{PE:.0f})^3 = {(10 / PE) ** 3:.2e}"]
    lines += [f"exercise 4: {.04 * 1.5 / PE:.2e}; with 4 pulses {.04 * 1.5 / PE + 3.287e-5:.2e}"]
    g, ng = X.gas_in_steam(3.2)
    lines += [f"exercise 5: 8/250 = 3.2 %; y = {g:.2e}"]
    lines += ["exercise 4: the pack of lesson e with 4 pulses and this leak"]
    lines += pack(7, .0165, .3, .04 * 1.5 / PE + X.air_after_pulses(4, 10, 100, PE))
    lines += ["exercise 6: 5 kg in 16.5 L, 300 L, 4 pulses"] + pack(5, .0165, .3, X.air_after_pulses(4, 10, 100, PE))
    Mc = K.condensate(10, .47, 20)
    q = Mc * K.S.vg / 240 + .03 * (PE - 10) / PE / 240
    lines += [f"exercise 7: Mc {Mc:.3f}, flow {q * 1e4:.2f}e-4 m3/s, A = {q / (4.53e-6 * 3000):.4f} m2"]
    f, x, lam, mean = K.water_left(4)
    lines += [f"exercise 8: T_v {t_sat(4):.2f}, mean hfg {mean:.0f}, x {x:.4f}, lambda {lam:.3f}, left {f:.3f}"]
    for city, h in (("herat", constant("elevation_herat")), ("kabul", constant("elevation_kabul"))):
        pa = p_atm(h)
        lines += [f"exercise 9: {city} P_atm {pa:.1f} kPa; gauge -80: {pa - 80:.1f} kPa absolute"]
    lines += [f"  sea level {X.ATM - 80:.1f}; ratio of air, 4 pulses: {((X.ATM - 80) / (p_atm(920) - 80)) ** 4:.1f}"]
    v10 = saturated(p=10)
    lines += [f"hfg(230) {saturated(p=230).hfg:.1f}; 10 kPa: hfg {v10.hfg:.1f}, vg {v10.vg:.2f};"]
    lines += [f"steam 100 C: {1 / saturated(t=100).vg:.3f} kg/m3; air 20 C: {X.ATM * 28.96 / X.R / 293.15:.3f}"]
    lines += [f"4 pulses + leak limit: T centre = {X.mixture_temperature(PE, .378):.1f}"]
    lines += [f"self-test a3: y = {1 - p_sat(133) / 304:.4f}"]
    write_output(__file__, "examples", lines)


if __name__ == "__main__":
    main()
