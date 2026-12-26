"""Chapter 22, lessons on the door and on independent protection.

    python companion/ch22/ch22_door.py
"""
from __future__ import annotations

import math
import os
import random
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read, write_output  # noqa: E402
from steam import saturated  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
R_AIR = constant("gas_constant") / constant("molar_mass_dry_air") * 1000      # J/(kg K)
FAIL = 0.02                 # 1/a, rate of hidden failures of one pressure switch (assumed, as in chapter 8)
COLD = 20.0                 # C, walls of a sterilizer before a cold start (assumed, as in chapter 34)
LEFT = 0.5                  # 1/a, cycles that end with pressure left in the chamber (assumed)


def door_area():
    return math.pi / 4 * (read("design", "door_gasket_diameter") / 1000) ** 2      # m2; pi = 3.14159


def force(gauge):
    """kN on the closed door for a gauge pressure in kPa."""
    return gauge * door_area()


# [start: crack]
def crack_time(gauge, gap=0.008, cd=0.6, t=100.0, left=0.0):
    """Seconds until the gauge pressure (kPa) has fallen to `left` through a gap around the door.
    Small gauge pressure, air at t (C): V/(R T) dP/dt = -Cd A sqrt(2 rho dP)."""
    p0 = read("design", "atmospheric_pressure") * 1000
    tk = t + 273.15
    rho = p0 / (R_AIR * tk)
    area = math.pi * read("design", "door_gasket_diameter") / 1000 * gap
    speed = R_AIR * tk / read("design", "chamber_volume") * cd * area * math.sqrt(2 * rho)
    return 2 * (math.sqrt(1000 * gauge) - math.sqrt(1000 * left)) / speed
# [end: crack]


# [start: dead]
def dead_one(rate, interval):
    """Mean share of time in which one switch has a hidden failure."""
    x = rate * interval
    return 1 - (1 - math.exp(-x)) / x


def dead_two(rate, interval, beta=0.0):
    """Both of two switches failed: independent part (mean of the square) + common part."""
    free, common = (1 - beta) * rate, beta * rate
    x = free * interval
    both = 1 - 2 * (1 - math.exp(-x)) / x + (1 - math.exp(-2 * x)) / (2 * x)
    return both + (dead_one(common, interval) if beta else 0.0)
# [end: dead]


def dead_two_random(rate, interval, beta, trials, seed=1):
    """Second route: draw the failure times."""
    rng, lost = random.Random(seed), 0.0
    for _ in range(trials):
        a, b = (rng.expovariate((1 - beta) * rate) for _ in "ab")
        c = rng.expovariate(beta * rate) if beta else math.inf
        lost += max(0.0, interval - min(max(a, b), c))
    return lost / trials / interval


def main():
    a = door_area()
    ph, pk = read("design", "atmospheric_pressure"), read("design", "atmospheric_pressure_kabul")
    p0 = constant("standard_atmosphere_pressure")
    lines = [f"door area {a:.4f} m2; at 134 C {force(read('design', 'exposure_pressure_gauge')):.1f} kN"]
    for name, g in (("3 kPa", 3), ("10 kPa", 10), ("18 kPa", 18), ("20 kPa", 20), ("1.0 kPa", 1), ("0.05 kPa", .05),
                    ("Herat: absolute switch at 101.325", p0 - ph), ("Kabul: the same", p0 - pk)):
        lines.append(f"  {name}: {g:.2f} kPa -> {force(g):.3f} kN = {force(g) / 9.80665 * 1000:.0f} kg")
    lines.append(f"gauge pressure for 100 N: {0.1 / a:.3f} kPa; for 250 N {0.25 / a:.3f} kPa")
    d2, n = read("revised_vessel", "door_pressure_diameter_revised"), read("revised_vessel", "door_release_force")
    a2 = math.pi / 4 * (d2 / 1000) ** 2
    lines.append(f"revised, outer edge of the gasket {d2} mm: area {a2:.4f} m2; {n:.0f} N = {n / a2:.0f} Pa; "
                 f"switch with an error of 0.05 kPa: at most {math.floor(n / a2 / 10) / 100 - .05:.2f} kPa")
    g = lambda k: read("revised_vessel", k)                                                 # noqa: E731
    hot = read("design", "exposure_temperature")
    step = hot - COLD
    lines.append(f"jacket ahead of the chamber, sudden step from {COLD:.0f} to {hot:.0f} C = {step:.0f} C: "
                 f"{step * g('jacket_lag_share_corroded'):.0f} C, unequal films {step * g('jacket_lag_share_unequal_films'):.0f} C; "
                 f"limit {g('jacket_chamber_difference_limit'):.0f} C, at {g('jacket_warming_rate_limit'):.0f} C/min "
                 f"{g('jacket_difference_at_warming_limit'):.0f} C; warming takes {step / g('jacket_warming_rate_limit'):.1f} min")
    rho = ph * 1000 / (R_AIR * 373.15)
    lines += [f"air 100 C: rho {rho:.3f} kg/m3; speed at 10 kPa {math.sqrt(2e4 / rho):.0f} m/s; gap area {math.pi * .008:.4f} m2",
              f"8 mm gap: 10 kPa gone in {crack_time(10):.3f} s, 20 kPa in {crack_time(20):.3f} s"]
    s = saturated(p=ph + 10)
    s0 = saturated(p=ph)
    lines.append(f"water at {ph + 10:.1f} kPa boils at {s.t:.2f} C, at {ph:.2f} at {s0.t:.2f}: 1 kg gives "
                 f"{(s.hf - s0.hf) / s0.hfg * 1000:.1f} g steam = {(s.hf - s0.hf) / s0.hfg * s0.vg * 1000:.1f} L")
    write_output(__file__, "d_door", [w for x in lines for w in textwrap.wrap(x, 78, subsequent_indent="    ")])

    beta = read("design", "common_cause_fraction")
    week = 1 / 52
    lines = [f"rate {FAIL} 1/a, beta {beta}, pressure left {LEFT} 1/a"]
    for name, t in (("1 year", 1.0), ("1 month", 1 / 12), ("1 week", week)):
        one, two, com = dead_one(FAIL, t), dead_two(FAIL, t), dead_two(FAIL, t, beta)
        lines.append(f"{name}: one {one:.3e}  two independent {two:.3e}  two with common {com:.3e}")
        lines.append(f"   dangerous openings per year {LEFT * one:.2e} {LEFT * two:.2e} {LEFT * com:.2e}; "
                     f"one in {1 / (LEFT * one):.0f}, {1 / (LEFT * two):.0f}, {1 / (LEFT * com):.0f} years")
    x = FAIL
    lines += [f"approximations at 1 year: x/2 {x / 2:.4f}; x2/3 {x * x / 3:.3e}; (x/2)^2 {(x / 2) ** 2:.3e}; "
              f"common beta x/2 {beta * x / 2:.2e}; ((1-b)x)2/3 {((1 - beta) * x) ** 2 / 3:.2e}",
              f"cycles per sterilizer and year today {read('design', 'cycles_today') / read('design', 'sterilizers_total') * 365:.0f}"]
    write_output(__file__, "e_protection", [w for x in lines for w in textwrap.wrap(x, 78, subsequent_indent="    ")])
    with open(os.path.join(DATA, "ch22-dead.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("days,one,two,common\n")
        for i in range(0, 41):
            d = 7 * (730 / 7) ** (i / 40)
            t = d / 365
            fh.write(f"{d:.3f},{dead_one(FAIL, t):.4e},{dead_two(FAIL, t):.4e},{dead_two(FAIL, t, beta):.4e}\n")


if __name__ == "__main__":
    main()
