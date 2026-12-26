"""Chapter 22, lesson on measuring points: pressure and temperature as a check of each other.

    python companion/ch22/ch22_points.py
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read, write_output  # noqa: E402
from steam import p_sat, saturated, t_sat  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
T_LOW, T_HIGH = 134.0, 137.0                # sterilization temperature band (shtm0101c, Table 1)
U_T = 0.24                                  # C, standard uncertainty of the drain temperature (assumed)
SPAN, ERROR = 400.0, 0.0025                 # kPa absolute, share of span (assumed)


def slope(t):
    """dT/dP on the saturation line, C/kPa, from Clausius-Clapeyron."""
    s = saturated(t=t)
    return (t + 273.15) * (s.vg - s.vf) / s.hfg          # K m3/kJ = K/kPa


# [start: air]
def temperature_gap(p, air):
    """T_sat(P) minus the temperature of saturated steam that carries the mole fraction `air`."""
    return t_sat(p) - t_sat((1 - air) * p)


def air_from_gap(p, gap):
    return 1 - p_sat(t_sat(p) - gap) / p
# [end: air]


def budget():
    """Standard uncertainty of the gap between the two routes."""
    u_p = ERROR * SPAN / math.sqrt(3)
    return u_p, u_p * slope(T_LOW), math.hypot(U_T, u_p * slope(T_LOW))


def main():
    p = read("design", "exposure_pressure")
    u_p, u_tp, u_gap = budget()
    lines = [f"P_sat(134) = {p_sat(134):.2f}; design {p}; P_sat(135.5) = {p_sat(135.5):.2f}; P_sat(137) = {p_sat(137):.2f}",
             f"dT/dP at 134 C = {slope(134):.4f} C/kPa; finite difference {(t_sat(p + 1) - t_sat(p - 1)) / 2:.4f}",
             f"v_g {saturated(t=134).vg:.4f} h_fg {saturated(t=134).hfg:.1f}",
             f"10 kPa (0.1 bar) = {10 * slope(134):.2f} C",
             f"pressure limit {ERROR * SPAN:.2f} kPa, u_p {u_p:.3f} kPa = {u_tp:.3f} C; u_gap {u_gap:.3f}, 2u {2 * u_gap:.2f} C",
             f"smallest air fraction seen (gap = 2u): {100 * air_from_gap(p, 2 * u_gap):.2f} %",
             f"gap 1.0 C: air {100 * air_from_gap(p, 1.0):.2f} %; gap 2.0 C: {100 * air_from_gap(p, 2.0):.2f} %"]
    for y in (.01, .02, .05, .10):
        lines.append(f"  air {100 * y:4.1f} %  gap {temperature_gap(p, y):.2f} C   linear {y * p * slope(134):.2f}")
    p0 = constant("standard_atmosphere_pressure")
    ph, pk = read("design", "atmospheric_pressure"), read("design", "atmospheric_pressure_kabul")
    for name, pa in (("Herat", ph), ("Kabul", pk)):
        lines.append(f"{name}: gauge reading at 134 C {p - pa:.2f}; if the program adds {p0}: T_sat "
                     f"{t_sat(p - pa + p0):.2f} C shown, error {t_sat(p - pa + p0) - 134:.2f}")
        want = p - p0
        lines.append(f"   gauge setting copied from sea level {want:.2f}: real temperature {t_sat(want + pa):.2f} C")
    limit = constant("leak_test_limit_10min")
    lines += [f"leak test {limit} kPa in 10 min; 0.25 % of 400 kPa = {ERROR * SPAN:.2f}; of 20 kPa = {ERROR * 20:.3f} kPa",
              f"16-bit step of a 400 kPa range {400 / 65536:.4f}; 12-bit step {400 / 4096:.3f} kPa"]
    write_output(__file__, "a_points", [w for s in lines for w in textwrap.wrap(s, 78, subsequent_indent="    ")])
    with open(os.path.join(DATA, "ch22-air.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("air,gap\n")
        for i in range(0, 41):
            y = i * .0025
            fh.write(f"{100 * y:.2f},{temperature_gap(p, y) if y else 0:.4f}\n")


if __name__ == "__main__":
    main()
