"""Chapter 41: teaching record of ten probes, calibration before and after, guard band, tolerance limit.

    python companion/ch41/ch41_probes.py

All readings are invented for teaching. Temperatures in C.
"""
from __future__ import annotations

import math
import os
import random
import sys
from statistics import NormalDist, mean, stdev

from scipy.stats import nct

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import read, write_output  # noqa: E402
from ch41_count import bound_no_failure, write_csv  # noqa: E402
from steam import p_sat  # noqa: E402

T_LOW = read("design", "exposure_temperature")      # 134 C, lower limit
T_HIGH = 137.0                                      # upper limit of the band, HTM 01-01 Part C, table 1
# lowest reading of each probe in the measuring window (last 3 of the 4 minutes), runs 1 to 3
READINGS = {1: (135.21, 135.18, 135.24), 2: (135.12, 135.15, 135.09), 3: (135.26, 135.22, 135.25),
            4: (135.04, 135.10, 135.07), 5: (135.17, 135.13, 135.19), 6: (134.98, 134.94, 135.01),
            7: (134.52, 134.46, 134.41), 8: (135.09, 135.02, 135.06), 9: (135.31, 135.28, 135.33),
            10: (135.24, 135.20, 135.27)}
# correction = reference minus reading at 134 C: (before the runs, after the runs)
CORRECTION = {1: (.02, .05), 2: (-.03, -.01), 3: (.00, -.04), 4: (.04, .06), 5: (-.01, .02),
              6: (.05, .03), 7: (-.02, -.47), 8: (.01, -.02), 9: (-.04, -.05), 10: (.02, .01)}
DRIFT_LIMIT = 0.20                                  # allowed change between the two calibrations
# half-widths or standard uncertainties of the corrected temperature
PARTS = {"reference thermometer (2u = 0.10)": .10 / 2, "drift, half-width 0.20": .20 / math.sqrt(3),
         "logger, half-width 0.10": .10 / math.sqrt(3), "calibration bath": .05}
# new protocol, fixed before the first run: ten runs, lowest corrected temperature of each
SECOND = (134.49, 134.42, 134.53, 134.44, 134.50, 134.46, 134.51, 134.40, 134.55, 134.43)
SECOND_HIGH = 135.90        # highest corrected temperature in the ten runs; invented, as all readings
SECOND_REFERENCE = 135.25   # mean of the lowest temperature at the reference point in the ten runs; invented
SECOND_EQUILIBRATION = 12   # s, longest equilibration time in the ten runs; invented
N = NormalDist()


def combined():
    return math.sqrt(sum(u * u for u in PARTS.values()))


# [start: basic]
def corrected(reading, correction):
    return reading + correction


def guard_band(u, risk=0.05):
    """Distance between limit and acceptance limit so that the risk at the limit is `risk`."""
    return N.inv_cdf(1 - risk) * u


def tolerance_factor(n, share=0.95, gamma=0.95):
    """k_n: mean - k_n * s lies below the (1 - share) quantile with confidence gamma."""
    return float(nct.ppf(gamma, n - 1, N.inv_cdf(share) * math.sqrt(n))) / math.sqrt(n)
# [end: basic]


def factor_by_drawing(n, share=0.95, gamma=0.95, trials=40_000, seed=7):
    """Second route: draw many samples of n and take the gamma quantile of (mean + z)/s."""
    rng, z, out = random.Random(seed), N.inv_cdf(share), []
    for _ in range(trials):
        x = [rng.gauss(0, 1) for _ in range(n)]
        m = sum(x) / n
        s = math.sqrt(sum((v - m) ** 2 for v in x) / (n - 1))
        out.append((m + z) / s)
    out.sort()
    return out[int(gamma * trials)]


def lower_limit(values, share=0.95, gamma=0.95):
    return mean(values) - tolerance_factor(len(values), share, gamma) * stdev(values)


def runs_for(margin, spread):
    """Smallest n with k_n * spread <= margin."""
    n = 2
    while tolerance_factor(n) * spread > margin:
        n += 1
    return n


def pass_chance(n, ratio):
    """Chance that n runs meet mean - k_n s >= limit if (true mean - limit)/(true spread) = ratio."""
    root = math.sqrt(n)
    return float(1 - nct.cdf(tolerance_factor(n) * root, n - 1, ratio * root))


def pass_by_drawing(n, ratio, trials=40_000, seed=11):
    """Second route: draw the runs themselves and count how often they pass."""
    rng, k, good = random.Random(seed), tolerance_factor(n), 0
    for _ in range(trials):
        x = [rng.gauss(ratio, 1) for _ in range(n)]
        m = sum(x) / n
        good += m - k * math.sqrt(sum((v - m) ** 2 for v in x) / (n - 1)) >= 0
    return good / trials


def main():
    u, w = combined(), guard_band(combined())
    acc = T_LOW + w
    raw = [min(r[i] for r in READINGS.values()) for i in range(3)]
    out = [f"{k}: u = {v:.4f}" for k, v in PARTS.items()]
    out += [f"u_c = {u:.4f}; guard band 1.645 u_c = {w:.4f}; acceptance limit {acc:.3f}",
            f"  upper acceptance limit {T_HIGH - w:.3f}",
            f"  risk with reading at 134.00: {N.cdf(0):.3f}; at 134.10: {N.cdf(-.1 / u):.3f}",
            f"lowest reading of each run: {raw}", "probe: correction before, after, change; corrected run 1 to 3"]
    for k, r in READINGS.items():
        a, b = CORRECTION[k]
        flag = "  OVER" if abs(b - a) > DRIFT_LIMIT else ""
        out.append(f"  {k:2d}: {a:+.2f} {b:+.2f} {b - a:+.2f} "
                   + " ".join(f"{corrected(v, a):.2f}" for v in r) + " / "
                   + " ".join(f"{corrected(v, b):.2f}" for v in r) + flag)
    for name, i in (("before", 0), ("after", 1)):
        x = [corrected(v, CORRECTION[7][i]) for v in READINGS[7]]
        out.append(f"probe 7, correction {name}: " + " ".join(f"{v:.2f}" for v in x)
                   + f"; lethal rate ratio {10 ** ((min(x) - T_LOW) / 10):.4f}")
    out += ["tolerance factor k_n (share 0.95, confidence 0.95):"]
    for n in (2, 3, 4, 5, 6, 7, 8, 10, 20, 50):
        out.append(f"  n = {n:2d}: {tolerance_factor(n):.3f}")
    out += [f"  by drawing: n = 3 {factor_by_drawing(3):.2f}; n = 6 {factor_by_drawing(6):.3f}",
            f"  spread known, n = 3: {N.inv_cdf(.95) * (1 + 1 / math.sqrt(3)):.3f}",
            f"  NIST examples: n = 43, 0.90, 0.99: {tolerance_factor(43, .9, .99):.4f}; "
            f"n = 6: {tolerance_factor(6, .9, .99):.4f}"]
    before = [corrected(v, CORRECTION[7][0]) for v in raw]
    after = [corrected(v, CORRECTION[7][1]) for v in raw]
    for name, x in (("three runs, before", before), ("second protocol", SECOND)):
        out += [f"{name}: mean {mean(x):.4f} s {stdev(x):.4f} k {tolerance_factor(len(x)):.3f}"
                f" lower limit {lower_limit(x):.3f}"]
    m, s = mean(before), stdev(before)
    out += [f"plan: margin {m - acc:.4f}; margin / s = {(m - acc) / s:.2f}; runs {runs_for(m - acc, s)}",
            f"  with the correction after the runs: mean {mean(after):.3f}, margin {mean(after) - acc:.3f}",
            "  chance to pass if the true ratio is this one:",
            "    " + ", ".join(f"n {n}: {pass_chance(n, (m - acc) / s):.2f}" for n in (3, 6, 7, 8, 10, 12)),
            f"  by drawing, n = 10: {pass_by_drawing(10, (m - acc) / s):.3f}",
            f"  {len(SECOND)} of {len(SECOND)} by counting only: theta < {bound_no_failure(len(SECOND)):.3f}",
            f"  machine time: {len(SECOND) * read('design', 'sterilizer_occupied_time') / 60:.1f} h",
            f"  second protocol: (mean - limit)/s = {(mean(SECOND) - acc) / stdev(SECOND):.2f}",
            f"  highest {SECOND_HIGH:.2f}; spread at most {SECOND_HIGH - min(SECOND):.2f} (allowed 2)",
            f"  shortest holding time {240 - SECOND_EQUILIBRATION} s = {(240 - SECOND_EQUILIBRATION) / 60:.1f} min"]
    offset = SECOND_REFERENCE - mean(SECOND)
    ref = round(offset, 2) + acc
    out += [f"  reference {SECOND_REFERENCE:.2f}, offset to point 7 {offset:.3f}; limit {ref:.3f}",
            f"  if the offset is air: p_sat {p_sat(135.25):.1f} and {p_sat(134.47):.1f}, "
            f"y = {1 - p_sat(134.47) / p_sat(135.25):.4f}",
            f"  after a shift of 0.09: share below the limit {N.cdf((ref - SECOND_REFERENCE + .09) / .06):.4f}",
            f"    as a share of the signals {N.cdf((ref - SECOND_REFERENCE + .09) / .06) / (N.cdf(-1.5) + N.cdf(-4.5)):.3f}"]
    ex = (134.62, 134.71, 134.55, 134.66, 134.59)
    out += [f"example 2: mean {mean(ex):.3f} s {stdev(ex):.4f} limit {lower_limit(ex):.3f}"]
    ex = (135.4, 134.9, 135.6, 134.8)
    out += [f"exercise: mean {mean(ex):.3f} s {stdev(ex):.4f} limit {lower_limit(ex):.3f}"]
    write_output(__file__, "b_probes", out)
    write_csv("ch41-factor.csv", ["n", "k"], [(n, f"{tolerance_factor(n):.4f}") for n in range(3, 31)])
    write_csv("ch41-guard.csv", ["t", "f"], [(f"{acc + i * .01:.3f}", f"{N.pdf(i * .01 / u):.5f}")
                                             for i in range(-60, 61)])


if __name__ == "__main__":
    main()
