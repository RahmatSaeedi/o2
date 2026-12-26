"""How fast a register of standards goes out of date (appendix H).

n rows, watched for a window W: K new editions were seen.
  rate per row           lam = K / (n W)
  expected new editions  E   = m lam t       (m designations, time t)
  chance of at least one P   = 1 - exp(-E)   (independent, even rate)
  time for a chosen P    t   = -ln(1 - P) / (m lam)
Run:  python companion/appH/appH_ageing.py
"""
from __future__ import annotations

import datetime
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from appH_register import load  # noqa: E402
from bookdata import write_output  # noqa: E402

W = 5.0                     # years


def inside(date: str, end: datetime.date) -> bool:
    """Is an edition date in the last W years? A date known only by its month (or year) counts
    from the first day of that month (year); no row of the register lies in the doubtful month."""
    part = [int(x) for x in str(date).split("-")] + [1, 1]
    return end.replace(year=end.year - int(W)) <= datetime.date(*part[:3]) <= end


def count(data: dict) -> list[tuple[str, int]]:
    """(designation, new editions in the window) for every row that shows a date."""
    return [(r["d"], sum(inside(d, data["opened"]) for d in [r["date"], *r.get("more", [])]))
            for r in data["standards"] if not r.get("nodate")]


def by_group(data: dict) -> dict[str, tuple[int, int]]:
    """Dated rows and new editions of every subject table."""
    c = dict(count(data))
    return {g: (sum(r["g"] == g for r in data["standards"] if r["d"] in c),
                sum(c[r["d"]] for r in data["standards"] if r["g"] == g and r["d"] in c)) for g in data["groups"]}


def rate(k: int, n: int, w: float = W) -> float:
    return k / (n * w)


def expected(m: float, lam: float, t: float) -> float:
    return m * lam * t


def chance(m: float, lam: float, t: float) -> float:
    return 1 - math.exp(-expected(m, lam, t))


def interval(m: float, lam: float, p: float) -> float:
    return -math.log(1 - p) / (m * lam)


def simulate(m: int, lam: float, t: float, runs: int = 40000, steps: int = 50, seed: int = 8) -> float:
    """Second route: in every small step each row gets a new edition with chance lam dt."""
    rnd, q = random.Random(seed), lam * t / steps
    return sum(any(rnd.random() < q for _ in range(m * steps)) for _ in range(runs)) / runs


def main() -> None:
    data = load()
    rows = count(data)
    n, k = len(rows), sum(c for _, c in rows)
    lam, zero = rate(k, n), sum(c == 0 for _, c in rows)
    m, t = 8, 1.5
    lines = [f"window: {W:.0f} years before {data['opened']}",
             f"rows with a date n = {n}, new editions seen K = {k}",
             f"rate lam = K/(nW) = {lam:.4f} per row and year (one in {1 / lam:.1f} years)",
             f"relative standard uncertainty 1/sqrt(K) = {1 / math.sqrt(k):.2f}",
             f"rows without a new edition: {zero}, share {zero / n:.2f};"
             f" exp(-lam W) = {math.exp(-lam * W):.2f}", "",
             f"contract with m = {m} designations, t = {t} years",
             f"expected new editions E = {expected(m, lam, t):.2f}",
             f"chance of at least one P = {chance(m, lam, t):.3f}",
             f"time for P = 0.20: {interval(m, lam, .2):.3f} years = {365.25 * interval(m, lam, .2):.0f} days",
             "", "m      t (years)   E      P"]
    for mm, tt in [(1, 1), (1, 1.5), (1, 5), (8, .25), (8, .5), (8, 1), (8, 1.5), (n, 1), (n, 1.5)]:
        lines.append(f"{mm:<7}{tt:<11}{expected(mm, lam, tt):5.2f}  {chance(mm, lam, tt):.3f}")
    d = lam / math.sqrt(k)
    lines += ["", f"rate one standard uncertainty lower / higher: {lam - d:.3f} / {lam + d:.3f}",
              f"P of the contract with them: {chance(m, lam - d, t):.2f} / {chance(m, lam + d, t):.2f}",
              "", "example: 12 designations, 14 months",
              f"E = {expected(12, lam, 14 / 12):.2f}, P = {chance(12, lam, 14 / 12):.2f},"
              f" time for P = 0.10: {365.25 * interval(12, lam, .1):.0f} days",
              "", "exercise: own list, n = 20, W = 3, K = 5",
              f"lam = {rate(5, 20, 3):.3f}, 1/sqrt(K) = {1 / math.sqrt(5):.2f},"
              f" one year of the list: E = {5 / 3:.2f}, P = {1 - math.exp(-5 / 3):.2f}",
              "exercise: 3 designations at 0.30, 5 at 0.10, one year",
              f"E = {3 * .3 + 5 * .1:.2f}, P = {1 - math.exp(-1.4):.3f}"]
    lines += ["", "rate of each table, and the contract (8 designations, 1.5 years) at that rate",
              "table      rows  editions  rate    P"]
    for g, (gn, gk) in by_group(data).items():
        lines.append(f"{g:<11}{gn:<6}{gk:<10}{rate(gk, gn):.3f}   {chance(8, rate(gk, gn), 1.5):.2f}")
    lines += [f"scatter of the unchanged share, sqrt(q(1-q)/n): {math.sqrt(math.exp(-lam * W) * (1 - math.exp(-lam * W)) / n):.2f}"]
    lines += ["", "rows with a new edition: " + str(n - zero)]
    lines += [f"  {d:<32}{c}" for d, c in rows if c]
    write_output(__file__, "b_ageing", lines)
    with open(os.path.join(ROOT, "diagrams", "data", "appH-ageing.csv"), "w", newline="\n") as fh:
        fh.write("t,p1,p3,p8\n")
        for i in range(61):
            x = i / 20
            fh.write(f"{x:.2f}," + ",".join(f"{100 * chance(v, lam, x):.2f}" for v in (1, 3, 8)) + "\n")


if __name__ == "__main__":
    main()
