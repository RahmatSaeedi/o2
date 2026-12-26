"""Chapter 44: reserve against repair time, backlog, value of the spare sterilizer, spare parts.

    python companion/ch44/ch44_service.py
"""
from __future__ import annotations

import math
import os
import random
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import read, write_output  # noqa: E402


def d(key):
    return read("design", key)


HOURS = 8760.0
DAYS = d("working_days_per_year")
SHIFT = d("sterilizer_day_end") - d("sterilizer_day_start")
SERVICE_DAYS = 8.0             # days a year that one sterilizer is out for planned work (teaching value)
SPARE_PRICE = 120000.0         # USD, one sterilizer installed (teaching value)


# [start: reserve]
def interruptions(mtbf, mttr, reserve):
    """Failures per year, chance that the repair outlasts the reserve, interruptions and hours lost per year."""
    nu = HOURS / mtbf
    longer = math.exp(-reserve / mttr)
    return nu, longer, nu * longer, nu * longer * mttr
# [end: reserve]


def simulated(mtbf, mttr, reserve, years, seed=44):
    """The same by playing single failures and repairs at random."""
    rng, t, count, lost = random.Random(seed), 0.0, 0, 0.0
    while t < years * HOURS:
        t += rng.expovariate(1 / mtbf)
        r = rng.expovariate(1 / mttr)
        if r > reserve:
            count, lost = count + 1, lost + r - reserve
        t += r
    return count / years, lost / years


def catch_up(days_out, load, capacity):
    """Days needed after a stop to work off the loads that waited."""
    return days_out * load / (capacity - load) if capacity > load else math.inf


# [start: spare]
def at_least(k, n, u, beta):
    """Unavailability of 'at least k of n work' (chapter 33: binomial, share beta common)."""
    if k > n:
        return 1.0
    if k == n:
        return 1 - (1 - u) ** n
    own, common = u * (1 - beta), u * beta
    down = sum(math.comb(n, j) * own ** j * (1 - own) ** (n - j) for j in range(n - k + 1, n + 1))
    return 1 - (1 - down) * (1 - common)


def short_hours(k, n, service=SERVICE_DAYS):
    """Working hours a year with fewer than k of n sterilizers, planned work counted."""
    u = d("sterilizer_mttr") / (d("sterilizer_mtbf") + d("sterilizer_mttr"))
    beta, q = d("common_cause_fraction"), n * service / DAYS
    return ((1 - q) * at_least(k, n, u, beta) + q * at_least(k, n - 1, u, beta)) * SHIFT * DAYS
# [end: spare]


def spare_cost_per_year():
    return SPARE_PRICE * (1 / d("present_worth_factor") + d("maintenance_cost_fraction"))


def poisson_stock(mean, cover):
    """Smallest stock s with P(N <= s) >= cover for a Poisson number of failures N."""
    s, p = 0, math.exp(-mean)
    total = p
    while total < cover:
        s += 1
        p *= mean / s
        total += p
    return s, total


def years_to_full(load0, capacity, growth):
    return math.log(capacity / load0) / math.log(1 + growth)


def report():
    mtbf, mttr = d("pretreatment_mtbf"), d("pretreatment_mttr")
    out = ["Reserve against repair time (single pretreatment line)"]
    for r, m in ((0, mttr), (4, mttr), (8, mttr), (21.4, mttr), (4, 2.0)):
        nu, x, n, h = interruptions(mtbf, m, r)
        out.append(f"  reserve {r:5.1f} h, repair {m:3.0f} h: {nu:.3f}/a x {x:.4f} = {n:.4f} stops/a, {h:.3f} h/a")
    nu = HOURS / mtbf
    out.append(f"  reserve for 0.1 stops a year {mttr * math.log(nu / 0.1):.2f} h")
    a = simulated(mtbf, mttr, 4, 20000)
    out.append(f"  random play, 20000 years: {a[0]:.3f} stops/a, {a[1]:.3f} h/a")
    w, one = d("cycles_design_year_mean"), d("cycles_per_sterilizer_day")
    out.append("Backlog after one day without steam")
    for n in (3, 4, 5):
        c = n * one
        out.append(f"  {n} machines: capacity {c:.2f}/d, mean load {w:.2f}/d, catch-up {catch_up(1, w, c):.2f} d")
    c4 = 4 * one
    out.append(f"  design day 54 loads, 4 machines: {catch_up(1, 54, c4):.0f} d; 5 machines {catch_up(1, 54, 5 * one):.2f} d")
    night = 24 / SHIFT * one
    for n, load in ((4, w), (4, 54)):
        out.append(f"  with a night shift, {n} machines {n * night:.1f}/d, load {load:.1f}: catch-up {catch_up(1, load, n * night):.2f} d")
    slow = d("sterilizer_occupied_time") / read("revised_steam", "sterilizer_occupied_time")
    out.append(f"  revised cycle, 4 machines {c4 * slow:.2f}/d, free {c4 * slow - w:.1f}/d: catch-up {catch_up(1, w, c4 * slow):.2f} d; "
               f"with a night shift {catch_up(1, w, 4 * night * slow):.2f} d; design day without it {catch_up(1, 54, c4 * slow)}")
    fuller = d("units_per_day_design_year") / (d("chamber_units") * 0.95)
    out.append(f"  loads filled to 0.95: {fuller:.2f}/d, catch-up with 4 machines {catch_up(1, fuller, c4):.2f} d")
    s14 = (SHIFT - 1) * 60 / 14
    out.append(f"  start interval 14 min: {s14:.0f} starts/d, catch-up {catch_up(1, w, s14):.2f} d")
    out.append(f"  users without a tank: {interruptions(mtbf, mttr, 0)[3]:.1f} h/a, repair 2 h {interruptions(mtbf, 2, 0)[3]:.1f} h/a")
    flow = d("softened_water_process_design_day") / SHIFT
    lost = interruptions(mtbf, mttr, 0)[3]
    out.append(f"  soft-water tank of 2 m3: {flow:.2f} m3/h, covers {2 / flow:.2f} h, saves "
               f"{lost - interruptions(mtbf, mttr, 2 / flow)[3]:.2f} of {lost:.1f} h/a")
    out.append("Fifth sterilizer")
    cost = spare_cost_per_year()
    out.append(f"  cost per year {cost:.0f} USD (price {SPARE_PRICE:.0f})")
    u = d("sterilizer_mttr") / (d("sterilizer_mtbf") + d("sterilizer_mttr"))
    out.append(f"  u {u:.5f}; q5 {5 * SERVICE_DAYS / DAYS:.4f}; q4 {4 * SERVICE_DAYS / DAYS:.4f}")
    for k in (4, 3):
        a4, a5 = short_hours(k, 4), short_hours(k, 5)
        for n in (3, 4, 5):
            out.append(f"  P(fewer than {k} of {n}) {at_least(k, n, u, d('common_cause_fraction')):.5f}")
        out.append(f"  fewer than {k}: {a4:.1f} h/a with 4 machines, {a5:.1f} with 5; break-even "
                   f"{cost / (a4 - a5):.1f} USD/h")
    a4, a5 = short_hours(4, 4, 4), short_hours(4, 5, 4)
    b4, b5 = short_hours(3, 4, 4), short_hours(3, 5, 4)
    out.append(f"  if only 4 days were planned: {a4:.0f}, {a5:.0f}, {b4:.0f}, {b5:.0f} h/a; break-even "
               f"{cost / (a4 - a5):.0f} and {cost / (b4 - b5):.0f} USD/h; share 0.2 {cost / (0.2 * (a4 - a5) + 0.8 * (b4 - b5)):.0f}")
    out.append("Last purchase of controllers: 5 in use, 0.08 per year each, 8 years")
    mean = 5 * 0.08 * 8
    for cover in (0.5, 0.9, 0.95, 0.99):
        s, p = poisson_stock(mean, cover)
        out.append(f"  mean {mean:.1f}; cover {cover}: stock {s}, P = {p:.4f}")
    out.append(f"  P(N <= 3) = {sum(math.exp(-mean) * mean ** j / math.factorial(j) for j in range(4)):.4f}")
    load0 = d("units_per_day") * d("peak_day_factor") * (1 + d("emergency_reserve_fraction")) / d("units_per_cycle")
    out.append(f"Growth: design-day loads at opening {load0:.2f}, capacity of 4 machines {c4:.2f}")
    for g in (0.01, 0.02, 0.03):
        out.append(f"  growth {g}: full after {years_to_full(load0, c4, g):.1f} years; "
                   f"without the reserve share {years_to_full(load0 / 1.1, c4, g):.1f}")
    c4r = c4 * d("sterilizer_occupied_time") / read("revised_steam", "sterilizer_occupied_time")
    out.append(f"  revised cycle: capacity {c4r:.2f}; growth 0.02: full after {years_to_full(load0, c4r, 0.02):.1f} years")
    out.append(f"Loop: transit {d('dialysis_loop_volume') / d('dialysis_loop_flow') / 1000 * 3600:.0f} s; "
               f"in 60 s {60 * d('dialysis_loop_velocity'):.0f} m of {d('dialysis_loop_length')} m")
    out.append(f"Cold steam main and 5 branches: {d('steam_main_warm_up_condensate') + 5 * d('steam_branch_warm_up_condensate'):.2f} kg water")
    return out


def main():
    write_output(__file__, "service", [w for s in report() for w in textwrap.wrap(s, 78, subsequent_indent="    ")])
    folder = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    w, one = d("cycles_design_year_mean"), d("cycles_per_sterilizer_day")
    with open(os.path.join(folder, "ch44-backlog.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("t,four,five\n")
        for k in range(0, 101):
            t = k * 0.05
            row = [w * min(t, 1) - (n * one - w) * max(0, t - 1) for n in (4, 5)]
            fh.write(f"{t:.2f},{max(row[0], 0):.4f},{max(row[1], 0):.4f}\n")
    with open(os.path.join(folder, "ch44-reserve.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("t,slow,fast\n")
        for k in range(0, 97):
            t = k * 0.25
            fh.write(f"{t:.2f},{interruptions(6000, 8, t)[2]:.5f},{interruptions(6000, 2, t)[2]:.6f}\n")


if __name__ == "__main__":
    main()
