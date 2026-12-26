"""Chapter 41: what each kind of evidence can see; equilibration time; control chart.

    python companion/ch41/ch41_evidence.py
"""
from __future__ import annotations

import math
import os
import random
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import constant, read, write_output  # noqa: E402
from ch41_count import write_csv  # noqa: E402
from steam import p_sat, t_sat  # noqa: E402

D121 = constant("teaching_spore_d_value_121_1")
REFERENCE = 135.25                 # C, mean of the machine sensor at the reference point (ch41_probes)
SPORES = 1e6                       # spores of one biological indicator, assumed
N = NormalDist()


def lethal_rate(t):
    return 10 ** ((t - constant("lethality_reference_temperature")) / constant("lethality_reference_z_value"))


# [start: basic]
def negative_indicator(minutes, t=134.0, spores=SPORES):
    """Probability that no spore of the indicator survives an exposure at t."""
    return math.exp(-spores * 10 ** (-lethal_rate(t) * minutes / D121))


def time_for(prob, t=134.0, spores=SPORES):
    """Exposure (min) after which the indicator is negative with this probability."""
    return D121 / lethal_rate(t) * math.log10(spores / -math.log(prob))


def equilibration(tau, start_gap, margin):
    """Time until a first-order item is only `margin` below the chamber (same unit as tau)."""
    return tau * math.log(start_gap / margin)
# [end: basic]


def air_for_gap(t, gap):
    """Air fraction that lowers the steam temperature by gap at the total pressure p_sat(t)."""
    return 1 - p_sat(t - gap) / p_sat(t)


def signal(shift, width=3.0):
    """Probability that one point lies outside +-width standard deviations after a shift."""
    return N.cdf(-width + shift) + N.cdf(-width - shift)


def mean_run_length(shift, trials=20_000, seed=5):
    rng, total = random.Random(seed), 0
    for _ in range(trials):
        n = 1
        while abs(rng.gauss(shift, 1)) < 3:
            n += 1
        total += n
    return total / trials


def main():
    L = lethal_rate(134.0)
    hold = read("design", "exposure_time")
    out = [f"lethal rate at 134.0: {L:.2f}; D at 134: {D121 / L * 60:.2f} s",
           f"cycle: {hold:g} min at 134 = {hold * L:.1f} equivalent min",
           "indicator of 1e6 spores negative with probability:"]
    out += [f"  {p}: after {time_for(p) * 60:.1f} s" for p in (.05, .5, .95, .999)]
    out += [f"  share of {hold * 60:.0f} s: {time_for(.95) / hold:.3f}",
            f"  at 121.1 C, 0.95: {time_for(.95, 121.1):.2f} min",
            f"  lowest constant temperature with 0.95 in {hold:g} min: "
            f"{121.1 + 10 * math.log10(time_for(.95, 121.1) / hold):.1f} C",
            "equilibration time, tau 10 s, start gap 30 K:"]
    out += [f"  margin {m}: {equilibration(10, 30, m):.1f} s" for m in (1.5, 1.0, .5, .1)]
    out += [f"  start gap for 15 s with margin 1.5: {1.5 * math.exp(1.5):.2f} K",
            f"  volume of a full load: {read('design', 'chamber_volume') * read('design', 'chamber_volume_use'):.3f} m3",
            f"rate ratio 0.1 C below: {10 ** -.01:.4f}; 0.06 C: {10 ** -.006:.4f}"]
    p = p_sat(135.3)
    out += [f"p_sat(135.3) = {p:.2f} kPa abs; T_sat at 0.97 p = {t_sat(.97 * p):.2f} C",
            f"air fraction for a gap of 2 C at 135.3: {air_for_gap(135.3, 2):.4f}; "
            f"of 0.5 C: {air_for_gap(135.3, .5):.4f}", f"p_sat(133.3) = {p_sat(133.3):.1f}",
            f"p_sat(134) {p_sat(134):.1f}, (135.5) {p_sat(135.5):.1f}, (137) {p_sat(137):.1f} kPa abs"]
    atm = read("design", "atmospheric_pressure")
    out += [f"  gauge at 137 C in Herat: {p_sat(137) - atm:.1f} kPa"]
    d = read("design", "chamber_inside_diameter") / 1000
    length = read("design", "chamber_inside_length") / 1000
    v, units = read("design", "chamber_volume"), read("design", "chamber_units")
    out += [f"chamber volume per unit: full {v / units:.3f}, one unit {v:.3f} m3",
            f"largest box in the round chamber: {(d / math.sqrt(2)) ** 2 * length:.3f} m3",
            f"steel of one unit {read('design', 'load_steel_per_unit') / read('design', 'steel_density') * 1000:.2f} L",
            f"gap left 60 s after the start, tau 10 s: {6.7 * math.exp(-6):.3f} K",
            f"steel in the load: full {units * read('design', 'load_steel_per_unit'):.0f} kg",
            "control chart, limits 3 standard deviations:"]
    for d in (0, .5, 1, 1.5, 2, 3):
        out.append(f"  shift {d}: P = {signal(d):.5f}, mean run length {1 / signal(d):.1f}")
    per_day = read("design", "cycles_today") / read("design", "sterilizers_total")
    out += [f"  simulated, shift 1.5: {mean_run_length(1.5):.1f}",
            f"  cycles per sterilizer and day: {per_day:.2f}; 15 cycles = {15 / per_day:.1f} d",
            f"  shift 0.5: {1 / signal(.5) / per_day:.0f} d; false alarm of all machines every "
            f"{1 / signal(0) / read('design', 'cycles_today'):.1f} d",
            f"  first cycle after shift 0.09 C seen: {1 / signal(1.5):.1f} cycles = "
            f"{1 / signal(1.5) / per_day:.1f} d"]
    # leakage test, example: gas law correction
    t1, t2 = 60 + 273.15, 57 + 273.15
    p1, p2 = 6.00, 7.20
    p2c = p2 * t1 / t2
    rise = p2c - p1
    vol = v
    out += [f"leak test: seen {p2 - p1:.2f}, corrected p2 {p2c:.3f}, rise {rise:.3f} kPa in 10 min",
            f"  guard 1.645 x 0.05 = {1.645 * .05:.3f}; limit {1.3 - 1.645 * .05:.3f}",
            f"  air: {rise * vol / (8.314463e-3 * t1):.3f} mol in 10 min = "
            f"{rise * vol / 10 / 90.75 * 1000 * 295.15 / t1:.2f} L/min at Herat, 22 C"]
    write_output(__file__, "c_evidence", out)
    write_csv("ch41-indicator.csv", ["s", "p"], [(s, f"{negative_indicator(s / 60):.5f}") for s in range(15, 61)])
    rng = random.Random(145)      # a sample whose first signal lies near the mean run length
    rows = [(i, f"{REFERENCE + .06 * rng.gauss(0, 1) - (.09 if i > 30 else 0):.3f}") for i in range(1, 61)]
    first = next((i for i, x in rows if i > 30 and abs(float(x) - REFERENCE) > .18), None)
    print("first point outside:", first, "| any before 31:",
          [i for i, x in rows if i <= 30 and abs(float(x) - REFERENCE) > .18])
    write_csv("ch41-chart.csv", ["i", "t"], rows)


if __name__ == "__main__":
    main()
