"""Chapter 42: replacement before failure, hidden failures, calibration interval.

    python companion/ch42/ch42_replace.py
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import read  # noqa: E402
from ch42_base import save  # noqa: E402
from steam import p_sat  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
SCALE, SHAPE, PLANNED, FAILED = 18.0, 3.0, 1.0, 5.0      # months, -, cost units (invented)


def cost_rate(t, shape=SHAPE, scale=SCALE, planned=PLANNED, failed=FAILED):
    """Planned replacement every t, minimal repair of failures in between."""
    return planned / t + failed * t ** (shape - 1) / scale ** shape


def best(shape=SHAPE, scale=SCALE, planned=PLANNED, failed=FAILED):
    return scale * (planned / ((shape - 1) * failed)) ** (1 / shape)


def age_cost(t, shape=SHAPE, scale=SCALE, planned=PLANNED, failed=FAILED, steps=2000):
    """Second model: a failed part is replaced and its age returns to zero (cost of a cycle / its mean length)."""
    alive = lambda x: math.exp(-(x / scale) ** shape)                    # noqa: E731
    h = t / steps
    length = h * (0.5 + 0.5 * alive(t) + sum(alive(i * h) for i in range(1, steps)))
    return (planned * alive(t) + failed * (1 - alive(t))) / length


def unavailable(rate, interval):
    """Mean share of time in which a hidden failure is present and unknown."""
    x = rate * interval
    return 1 - (1 - math.exp(-x)) / x


def best_test(rate, duration):
    return math.sqrt(2 * duration / rate)


def main():
    t = best()
    rows = ["months  cost(shape 3)  cost(shape 1)  failures(shape 3)"]
    for x in (3, 6, round(t, 2), 12, 18, 24):
        rows.append(f"{x:6}  {cost_rate(x):.4f}  {cost_rate(x, 1.0):.4f}  {(x / SCALE) ** SHAPE:.4f}")
    rows += [f"best {t:.3f} months, cost {cost_rate(t):.4f}; terms {1 / t:.4f} {cost_rate(t) - 1 / t:.4f}",
             f"cost at 12 months / best {cost_rate(12) / cost_rate(t):.3f}; at 18 {cost_rate(18) / cost_rate(t):.3f}",
             f"exercise: scale 24, shape 2, cost ratio 8: {best(2, 24, 1, 8):.3f} months; rate {cost_rate(best(2, 24, 1, 8), 2, 24, 1, 8):.4f}", ""]
    ta = min((i / 100 for i in range(500, 1500)), key=lambda x: age_cost(x, steps=300))
    rows += [f"age replacement: best {ta:.1f} months; at 12 {age_cost(12) / age_cost(ta):.3f}, at 18 {age_cost(18) / age_cost(ta):.3f}", ""]
    lam = 1 / read("design", "generator_mtbf")
    rows += [f"standby generator, rate {lam:.3g} 1/h"]
    for h in (24, 168, 720, 8760):
        rows.append(f"  test every {h} h: exact {unavailable(lam, h):.4f}  half product {lam * h / 2:.4f}")
    b = best_test(lam, 1.0)
    rows += [f"  test of 1 h: best interval {b:.1f} h = {b / 24:.2f} d; loss {lam * b / 2 + 1 / b:.4f}; weekly {lam * 84 + 1 / 168:.4f}",
             f"  generator failures of two duty units in a year {2 * 8760 * lam:.2f}; meet a dead spare: monthly test {2 * 8760 * lam * unavailable(lam, 720):.3f}, weekly {2 * 8760 * lam * unavailable(lam, 168):.3f}"]
    door = 1 / (5 * 8760)
    rows += ["door interlock, one hidden failure in 5 years (invented)"]
    for h in (168, 2190, 8760):
        rows.append(f"  test every {h} h: exact {unavailable(door, h):.4f}  half product {door * h / 2:.4f}")
    rows += ["", "calibration: tolerance 0.5 K, 2 u_c 0.16 K, worst drift 0.22 K in 12 months"]
    rows += [f"  interval {(0.5 - 0.16) / (0.22 / 12):.2f} months; error after 12 months {0.22 + 0.16:.2f} K",
             f"  exercise: conductivity, tolerance 10 %, 2u 3 %, drift 0.9 % a month: {(10 - 3) / 0.9:.2f} months"]
    p1, p2 = p_sat(134), p_sat(133.3)
    rows += [f"found +0.7 K: lethal rate factor {10 ** -0.07:.4f}; 4 min count as {4 * 10 ** -0.07:.3f} min",
             f"p_sat 134: {p1:.2f}; 133.3: {p2:.2f}; difference {p1 - p2:.2f} kPa; slope {(p1 - p2) / .7:.2f} kPa/K"]
    n = read("design", "cycles_today") * read("design", "working_days_per_year") / read("design", "sterilizers_total")
    rows += [f"loads of one machine in a year {n:.0f}; in a quarter {n / 4:.0f}"]
    save(__file__, "replace", rows)
    with open(os.path.join(DATA, "ch42-cost.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["months", "wear", "constant"])
        for i in range(12, 97):
            x = i / 4
            w.writerow([x, f"{cost_rate(x):.5f}", f"{cost_rate(x, 1.0):.5f}"])


if __name__ == "__main__":
    main()
