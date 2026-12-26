"""Chapter 10: survivor curve, sterility assurance level, lethal rate and F0.

    python companion/ch10/ch10_lethality.py
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, write_output  # noqa: E402

LN10 = math.log(10)
T_REF = constant("lethality_reference_temperature")     # 121.1 C
Z_REF = constant("lethality_reference_z_value")         # 10 C
D_REF = constant("teaching_spore_d_value_121_1")        # 1.5 min, assumed
DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")

# sealed bottle, coolest point of the liquid: time (min), temperature (C); teaching record
BOTTLE = [(0, 100), (3, 109), (6, 115), (9, 119), (12, 121), (15, 121), (18, 117), (21, 108), (24, 98)]


# [start: basic]
def survivors(n0, t, d):
    """Average number of survivors after t minutes at one temperature."""
    return n0 * 10 ** (-t / d)


def lethal_rate(temp, z=Z_REF, ref=T_REF):
    """Equivalent minutes at the reference temperature gained per minute at temp."""
    return 10 ** ((temp - ref) / z)


def trapezoid(record, z=Z_REF):
    """F0 of a record [(minute, C), ...]: area under the lethal rate."""
    return sum((t2 - t1) * (lethal_rate(a, z) + lethal_rate(b, z)) / 2
               for (t1, a), (t2, b) in zip(record, record[1:]))
# [end: basic]


def ramp(t1, a, t2, b, z=Z_REF):
    """Exact F0 of one straight piece of a temperature record."""
    if a == b:
        return (t2 - t1) * lethal_rate(a, z)
    return z / LN10 * (lethal_rate(b, z) - lethal_rate(a, z)) * (t2 - t1) / (b - a)


def straight_pieces(record, z=Z_REF):
    return sum(ramp(t1, a, t2, b, z) for (t1, a), (t2, b) in zip(record, record[1:]))


def d_from_negatives(n0, minutes, negative, units):
    """D from the number of units without growth (Poisson)."""
    left = math.log(units / negative)
    return left, minutes / math.log10(n0 / left)


def activation_energy(z=Z_REF, t_c=T_REF):
    """J/mol, from the slope of log D at temperature t_c."""
    return LN10 * constant("gas_constant") * (t_c + 273.15) ** 2 / z


def arrhenius_rate(temp, energy, ref=T_REF):
    r, a, b = constant("gas_constant"), temp + 273.15, ref + 273.15
    return math.exp(energy / r * (1 / b - 1 / a))


def write_csv(name, header, rows):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows([[f"{x:.6g}" for x in r] for r in rows])


def main() -> None:
    k = LN10 / D_REF
    write_output(__file__, "a_survivors", [
        f"D = {D_REF} min, k = {k:.4f} 1/min, killed in the first minute {100 * (1 - math.exp(-k)):.1f} %",
        *[f"{t:5.1f} min: {survivors(1000, t, D_REF):12.4g}" for t in (0, 1.5, 3, 4.5, 6, 7.5, 9, 12, 13.5)],
        f"time to 1e-6 from 1e3: {D_REF * 9:.1f} min; from 10: {D_REF * 7:.1f}; from 1e6: {D_REF * 12:.1f}",
        "average survivors and probability of at least one",
        *[f"  {m:g}: {1 - math.exp(-m):.6g}" for m in (3, 1, .1, .01, 1e-3)],
        f"negatives in 20 at mean 0.1: {20 * math.exp(-.1):.1f}",
        f"units for 95 %% no growth at 1e-6: {math.log(20) / 1e-6:.3g}",
        f"packs non-sterile at mean 0.1 among 1000: {1000 * (1 - math.exp(-.1)):.0f}",
    ])
    left, d = d_from_negatives(2.6e6, 12, 8, 20)
    d17 = 1.7
    e = activation_energy()
    write_output(__file__, "b_temperature", [
        "lot S-308 (Mesa): 2.6e6 spores, D121 1.7 min, 8 of 20 without growth at 12 min",
        f"  mean left ln(20/8) = {left:.4f}, D = {d:.3f} min",
        f"  forecast with D 1.7 at 12 min: mean {survivors(2.6e6, 12, d17):.3f}, "
        f"no growth {20 * math.exp(-survivors(2.6e6, 12, d17)):.1f} of 20",
        f"  forecast at 14 min: D 1.7 {20 * math.exp(-survivors(2.6e6, 14, d17)):.1f},"
        f" D {d:.2f} {20 * math.exp(-survivors(2.6e6, 14, d)):.1f} of 20;"
        f" mean {survivors(2.6e6, 14, d):.4f}",
        "lethal rate, z = 10 / z = 7.5 / Arrhenius",
        *[f"  {t:6.1f} C {lethal_rate(t):9.4f} {lethal_rate(t, 7.5):9.4f} {arrhenius_rate(t, e):9.4f}"
          f"   D = {D_REF / lethal_rate(t):8.4f} min"
          for t in (100, 105, 111.1, 115, 121, 121.1, 124, 126, 127, 131.1, 132, 134, 135.5, 137)],
        "recommended pairs, F0:",
        *[f"  {m:4.1f} min at {t} C: {m * lethal_rate(t):.1f}" for t, m in
          ((121, 15), (134, 3), (121, 30), (132, 4), (134, 3.5))],
        *[f"error {x:+.1f} C: factor {10 ** (x / Z_REF):.3f}" for x in (-1, .5, 1, 2)],
        f"boiling at 97 C: D {D_REF / lethal_rate(97) / 60:.1f} h; at 100 C {D_REF / lethal_rate(100) / 60:.1f} h",
        f"certificate: D121 / D134 = {1.7 / .3:.1f}",
        f"activation energy {e / 1000:.1f} kJ/mol; z at 134 C {10 * 407.15 / 394.25:.2f},"
        f" at 105 C {10 * 378.15 / 394.25:.2f}",
        f"Arrhenius against constant z: 134 C {arrhenius_rate(134, e) / lethal_rate(134):.3f},"
        f" 105 C {arrhenius_rate(105, e) / lethal_rate(105):.3f}",
        *[f"Q10 = {q}: z = {10 / math.log10(q):.1f} C, E = {activation_energy(10 / math.log10(q)) / 1000:.0f} kJ/mol"
          for q in (2, 2.2, 4.6, 10, 18)],
        f"spores: E for z = 7.5: {activation_energy(7.5) / 1000:.0f} kJ/mol",
    ])
    tr, ex = trapezoid(BOTTLE), straight_pieces(BOTTLE)
    write_output(__file__, "c_bottle", [
        "t (min)  T (C)  L       area of the interval (trapezoid, exact ramp)",
        *[f"{t:5d} {T:7d} {lethal_rate(T):8.4f}" + (
            "" if i == 0 else f"  {trapezoid(BOTTLE[i - 1:i + 1]):7.4f} {straight_pieces(BOTTLE[i - 1:i + 1]):7.4f}")
          for i, (t, T) in enumerate(BOTTLE)],
        f"F0 = {tr:.3f} (trapezoid), {ex:.3f} (straight pieces), ratio {tr / ex:.4f}",
        f"only the hold 12 to 15 min: {trapezoid(BOTTLE[4:6]):.2f}; 9 to 18 min: {trapezoid(BOTTLE[3:7]):.2f}",
        f"heating up to 12 min {trapezoid(BOTTLE[:5]):.2f}, cooling after 15 min {trapezoid(BOTTLE[5:]):.2f}",
        f"log reduction with D {D_REF}: {tr / D_REF:.2f}; 10 spores per bottle -> {survivors(10, tr, D_REF):.2g}",
        f"  exact: {ex / D_REF:.2f}, {survivors(10, ex, D_REF):.2g}; with D 3: {ex / 3:.2f}",
        f"all temperatures 1 C too high: F0 {tr * 10 ** -.1:.2f} (trapezoid), {ex * 10 ** -.1:.2f} (exact)",
        f"F0 with z 7.5: {trapezoid(BOTTLE, 7.5):.2f}; z 12: {trapezoid(BOTTLE, 12):.2f}; exact with z 7.5: {straight_pieces(BOTTLE, 7.5):.2f}",
        f"mean of 119 and 109 is 114: L {lethal_rate(114):.3f}; mean of L"
        f" {(lethal_rate(119) + lethal_rate(109)) / 2:.3f}",
    ])
    write_csv("ch10-survivor.csv", ["t", "n"], [(i / 10, survivors(1000, i / 10, D_REF)) for i in range(0, 151)])
    write_csv("ch10-rate.csv", ["T", "ten", "seven", "arr"], [
        (t, lethal_rate(t), lethal_rate(t, 7.5), arrhenius_rate(t, e)) for t in [100 + i / 2 for i in range(81)]])
    fine, total = [], 0.0
    for (t1, a), (t2, b) in zip(BOTTLE, BOTTLE[1:]):
        for i in range(30):
            x = t1 + (t2 - t1) * i / 30
            fine.append((x, a + (b - a) * i / 30, lethal_rate(a + (b - a) * i / 30)))
    fine.append((24, 98, lethal_rate(98)))
    write_csv("ch10-bottle.csv", ["t", "T", "L"], fine)


if __name__ == "__main__":
    main()
