"""Chapter 42: samples, loads in question, repeated tests, work hours, spare parts, records.

    python companion/ch42/ch42_programme.py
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

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
D = lambda k: read("design", k)                                   # noqa: E731
YEAR = 8760.0


def poisson(k, m):
    return math.exp(-m) * m ** k / math.factorial(k)


def at_most(k, m):
    return sum(poisson(i, m) for i in range(k + 1))


def stock(m, service=0.95):
    s = 0
    while at_most(s, m) < service:
        s += 1
    return s


def upper_share(n, confidence=0.95):
    """Largest share of bad months that is still compatible with n good samples."""
    return 1 - (1 - confidence) ** (1 / n)


def at_least(k, n, a):
    """At least k of n independent equal units work."""
    return sum(math.comb(n, i) * a ** i * (1 - a) ** (n - i) for i in range(k, n + 1))


def interval(doubling, lab, react=1, limit=100, action=50):
    """Longest time to the next sample when the last accepted one was just below the action level, d."""
    return doubling * math.log2(limit / action) - lab - react


# name, units, hours out of service or of work each time, times a year: all invented
TASKS = [
    ("sterilizer weekly", 5, 1.5, 52), ("sterilizer quarterly", 5, 6, 4), ("sterilizer yearly", 5, 16, 1),
    ("generator weekly", 3, 0.25, 52), ("generator monthly", 3, 1, 12), ("generator yearly", 3, 12, 1),
    ("RO unit weekly", 4, 0.5, 52), ("RO unit cleaning", 4, 8, 2), ("RO unit yearly", 4, 6, 1),
    ("pretreatment weekly", 1, 1, 52), ("pretreatment yearly", 1, 16, 1),
    ("loop disinfection", 2, 4, 12), ("instrument check", 60, 1, 1)]
FAILING = [("sterilizer", 5, "sterilizer_mtbf"), ("generator", 3, "generator_mtbf"), ("first pass", 2, "first_pass_mtbf"),
           ("second pass", 2, "second_pass_mtbf"), ("pretreatment", 1, "pretreatment_mtbf")]
REPAIR_WORK, PAID, HANDS_ON = 6.0, 1800.0, 0.6
DAY_HOURS = 16.0


def days_out(kind):
    """Planned work of one machine in a year, one technician, in working days."""
    return sum(h * times for name, _, h, times in TASKS if name.startswith(kind)) / DAY_HOURS


def revised_need():
    """Machines on the design day when the occupied time grows from the first to the revised cycle."""
    longer = read("revised_steam", "sterilizer_occupied_time") / D("sterilizer_occupied_time")
    return D("cycles_design_day") / D("cycles_per_sterilizer_day") * longer


def main():
    rows = ["SAMPLES", "volume, mean count and chance to read <= 50/mL when the water has 100/mL"]
    for v in (0.1, 0.5, 1.0):
        rows.append(f"  {v} mL: mean {100 * v:.0f}, chance {at_most(int(50 * v + 1e-9), 100 * v):.2g}")
    rows += [f"  none found in 0.1 mL at 10/mL: {math.exp(-1):.3f}; in 1 mL: {math.exp(-10):.2g}"]
    rows += [f"  {n} good samples: up to {100 * upper_share(n):.1f} % bad; rule 3/n {300 / n:.1f} %" for n in (4, 12, 52)]
    rows += [f"  growth from 50 to 100 with doubling 10 d: {10 * math.log2(100 / 50):.0f} d; factor in 30 d {2 ** 3}; in 7 d {2 ** .7:.3f}",
             f"  growth constant {math.log(2) / 10:.4f} 1/d", ""]
    c = lambda t: 10 * 2 ** (t / 10)                                # noqa: E731
    rows += [f"  loop after disinfection 10/mL, doubling 10 d: 50 on day {10 * math.log2(5):.1f}, 100 on day {10 * math.log2(10):.1f}",
             f"  day 7: {c(7):.1f}; sample day 30: {c(30):.0f}; result day 37: {c(37):.0f}; latest first sample {10 * math.log2(10) - 7 - 1:.1f} d",
             f"  sample day 20: {c(20):.0f}; day 45: {c(45):.0f}; interval from the action level: result in 7 d {interval(10, 7):.0f} d, in 2 d {interval(10, 2):.0f} d;"
             f" doubling 5 d {interval(5, 7):.0f} d", ""]
    n = D("cycles_per_sterilizer_day")
    u = D("units_per_cycle")
    rows += ["LOADS IN QUESTION", f"  a day {n:.2f} loads {n * u:.0f} units; a week (7 d) {7 * n:.1f} loads {7 * n * u:.0f} units",
             "  bad machine passes with chance 0.2:"]
    rows += [f"   at least one pass in {k}: {1 - .8 ** k:.3f}; all {k} pass {0.2 ** k:.4f}" for k in (1, 2, 3)]
    rows += [f"  good machine fails with chance 0.02: three passes {0.98 ** 3:.4f}",
             f"  exercise: chance 0.1, five tries {1 - .9 ** 5:.4f}; three in a row {0.1 ** 3:.4f}", "", "WORK HOURS IN A YEAR"]
    total = 0.0
    group = {}
    for name, k, h, times in TASKS:
        w = k * h * times
        total += w
        group[name.split()[0]] = group.get(name.split()[0], 0) + w
        rows.append(f"  {name:22s} {k:3d} x {h:5.2f} h x {times:3d} = {w:6.0f}")
    rows.append("  groups: " + ", ".join(f"{a} {b:.0f}" for a, b in group.items()))
    fails = {a: k * YEAR / D(key) for a, k, key in FAILING}
    rep = sum(fails.values())
    rows += ["  failures a year: " + ", ".join(f"{a} {x:.1f}" for a, x in fails.items()),
             f"  planned {total:.0f} h; {rep:.1f} repairs x {REPAIR_WORK} h = {rep * REPAIR_WORK:.0f} h; sum {total + rep * REPAIR_WORK:.0f} h",
             f"  one technician {PAID * HANDS_ON:.0f} h; needed {(total + rep * REPAIR_WORK) / (PAID * HANDS_ON):.2f}",
             f"  out of service for plan, one sterilizer {1.5 * 52 + 24 + 16:.0f} h/a = {(78 + 40) / YEAR:.4f} of the year",
             f"   = {days_out('sterilizer'):.2f} days of {DAY_HOURS:.0f} h; revised plan {read('revised_steam', 'maintenance_days_per_machine')} d/a",
             f"  sterilizers for the design day: first cycle {D('cycles_design_day') / D('cycles_per_sterilizer_day'):.2f}, revised"
             f" {revised_need():.2f}, ch 19-20 {read('revised_steam', 'sterilizers_needed_design_day'):.2f}"]
    quiet = D("emergency_cases_per_day") * D("units_per_case") + D("units_wards_per_day") + D("other_units_per_day")
    rows += [f"  quiet day: {quiet:.0f} units, {quiet / u:.1f} loads, {quiet / u / n:.2f} machines; usual day {D('cycles_today') / n:.2f} machines;"
             f" design year {D('cycles_design_year_mean') / n:.2f}; design day {D('cycles_design_day') / n:.2f}", "", "SPARE PARTS"]
    m = 10 * 90 / 365
    rows += [f"  gaskets: mean demand in 90 d {m:.3f}"]
    rows += [f"   P({k}) {poisson(k, m):.4f}  at most {k}: {at_most(k, m):.4f}" for k in range(7)]
    rows += [f"  stock for 95 %: {stock(m)}; for 30 d: mean {10 * 30 / 365:.3f} stock {stock(10 * 30 / 365)}; 1.5 mean -> {stock(1.5)} ({at_most(stock(1.5), 1.5):.4f}, {at_most(stock(1.5) - 1, 1.5):.4f})"]
    rows.append(f"  shelf empty for a visitor: stock 3 {1 - at_most(2, m):.3f}, 5 {1 - at_most(4, m):.3f}, 6 {1 - at_most(5, m):.3f}")
    mtbf, mttr = D("sterilizer_mtbf"), D("sterilizer_mttr")
    for f in (0, 0.1, 0.3, 1):
        t = mttr + f * 720
        a = mtbf / (mtbf + t)
        rows.append(f"  share {f}: mean down time {t:.0f} h, one {a:.4f}, four of five {at_least(4, 5, a):.4f}, down {(1 - at_least(4, 5, a)) * YEAR:.0f} h/a")
    for big in (3000, 6000):
        rows.append(f"  share 0.1 with MTBF {big}: down {(1 - at_least(4, 5, big / (big + 96))) * YEAR:.0f} h/a")
    salt = D("softener_salt_design_day")
    rows += [f"  salt: {salt:.1f} kg/d, 21 d -> {21 * salt:.0f} kg, with 7 d more {28 * salt:.0f} kg; year {D('salt_per_year'):.0f} kg",
             f"  salt, revised design: {read('revised_water', 'softener_salt_design_day'):.1f} kg/d, 28 d -> {28 * read('revised_water', 'softener_salt_design_day'):.0f} kg", "", "RECORDS"]
    b = D("cycle_time") * 60 * 10 * 8
    c = D("cycles_design_year_mean") * D("working_days_per_year")
    rows += [f"  one cycle {b / 1e6:.3f} MB; {D('cycles_design_year_mean'):.2f} a day; {c:.0f} cycles a year; {b * c / 1e9:.2f} GB a year; ten years {b * c / 1e8:.1f} GB"]
    save(__file__, "programme", rows)
    with open(os.path.join(DATA, "ch42-spares.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["k", "p", "cum"])
        w.writerows([k, f"{100 * poisson(k, m):.3f}", f"{100 * at_most(k, m):.3f}"] for k in range(9))


if __name__ == "__main__":
    main()
