"""Chapter 41: what a number of successful runs shows about the share of failing cycles.

    python companion/ch41/ch41_count.py

theta = probability that one cycle fails its criterion, gamma = confidence level.
"""
from __future__ import annotations

import csv
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read, write_output  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")


# [start: basic]
def bound_no_failure(n, gamma=0.95):
    """Largest theta that still gives n successes in n runs with probability 1 - gamma."""
    return 1 - (1 - gamma) ** (1 / n)


def runs_needed(theta, gamma=0.95):
    """Smallest n for which n successes in n runs show a share of failures below theta."""
    return math.ceil(math.log(1 - gamma) / math.log(1 - theta))
# [end: basic]


def at_most(r, n, theta):
    """Probability of at most r failures in n independent runs."""
    return sum(math.comb(n, i) * theta ** i * (1 - theta) ** (n - i) for i in range(r + 1))


def bound(r, n, gamma=0.95):
    """Upper bound of theta after r failures in n runs (bisection)."""
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if at_most(r, n, mid) > 1 - gamma else (lo, mid)
    return (lo + hi) / 2


def runs_with_failures(r, theta, gamma=0.95):
    n = r + 1
    while at_most(r, n, theta) > 1 - gamma:
        n += 1
    return n


def passes_by_repeating(theta, m, n=3):
    """Probability that a process with failure share theta gives n of n at least once in m trials."""
    return 1 - (1 - (1 - theta) ** n) ** m


def simulate_repeating(theta, m, n=3, trials=200_000, seed=41):
    rng = random.Random(seed)
    good = sum(any(all(rng.random() > theta for _ in range(n)) for _ in range(m)) for _ in range(trials))
    return good / trials


def write_csv(name, head, rows):
    with open(os.path.join(DATA, name), "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def main():
    out = ["n of n runs successful: bound of theta at 0.95; estimate 3/n"]
    for n in (1, 2, 3, 5, 6, 8, 10, 12, 20, 30, 59, 100, 299):
        out.append(f"  n = {n:4d}   bound {bound_no_failure(n):.4f}   3/n {3 / n:.4f}")
    out.append(f"chance of 3 of 3 at theta 0.05 / 0.2 / 0.5: {.95**3:.4f} {.8**3:.4f} {.5**3:.4f}")
    for th in (0.10, 0.05, 0.01, 0.001, 1e-6):
        out.append(f"no failure, to show theta < {th:g}: {runs_needed(th)}")
    busy = read("design", "sterilizer_occupied_time")
    for n in (3, 10, 59):
        out.append(f"{n} runs of {busy:g} min on one sterilizer: {n * busy / 60:.1f} h")
    busy = read("revised_steam", "sterilizer_occupied_time")
    for n in (10, 59):
        out.append(f"  revised cycle, {n} runs of {busy:g} min: {n * busy / 60:.1f} h")
    out.append("with failures:")
    for r, n in ((0, 59), (1, 59), (1, 93), (2, 124), (1, 3), (1, 24)):
        out.append(f"  {r} of {n}: bound {bound(r, n):.4f}")
    out.append(f"  runs to show 0.05 with 1 failure: {runs_with_failures(1, .05)}; "
               f"with 2: {runs_with_failures(2, .05)}")
    out.append("repeating until 3 of 3 is seen: chance of success")
    for th in (0.05, 0.2, 0.3, 0.5):
        out.append(f"  theta {th}, m = 1, 2, 4, 6, 10: "
                   + " ".join(f"{passes_by_repeating(th, m):.4f}" for m in (1, 2, 4, 6, 10)))
    out.append(f"  simulated, theta 0.5, m = 4: {simulate_repeating(.5, 4):.4f}")
    year = read("design", "cycles_today") * 365 / read("design", "sterilizers_total")
    out.append(f"cycles of one sterilizer in a year at opening: {year:.0f}; "
               f"bound {bound_no_failure(year):.5f}")
    out.append(f"12 samples, none over the limit: {bound_no_failure(12):.4f}; 72: {bound_no_failure(72):.4f}")
    write_output(__file__, "a_count", out)
    write_csv("ch41-bound.csv", ["n", "b"], [(n, f"{bound_no_failure(n):.5f}") for n in range(1, 101)])
    write_csv("ch41-repeat.csv", ["m", "a", "b", "c"],
              [(m, *(f"{passes_by_repeating(t, m):.5f}" for t in (.2, .5, .7))) for m in range(1, 11)])


if __name__ == "__main__":
    main()
