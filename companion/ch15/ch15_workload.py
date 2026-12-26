"""Chapter 15: from operations to the units of the design day.

    python companion/ch15/ch15_workload.py

The formulas stand here once more, written from the chapter and not taken from
companion/design; the test compares the two programs.
"""
from __future__ import annotations

import csv
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for folder in (os.path.dirname(HERE), os.path.join(ROOT, "companion", "design")):
    if folder not in sys.path:
        sys.path.insert(0, folder)
from bookdata import constant, publish, read, write_output  # noqa: E402
from design_base import Book  # noqa: E402
import design_workload  # noqa: E402

SD_UNITS_PER_CASE = 1.5          # teaching value: spread of the units of one operation
DAYS_PER_YEAR_PER_PERSON = 220   # teaching value: working days of one employee in a year
SHIFT_HOURS = 8.0
FIRST_DAYS, OTHER_DAYS = 50, 300  # first working days of a week, and all the others, in a year of 350 days
INPUTS = ("hospital_beds bed_occupancy elective_rooms elective_cases_per_room emergency_cases_per_day units_per_case "
          "ward_units_per_occupied_bed other_units_per_day workload_growth_rate workload_growth_years peak_day_factor "
          "emergency_reserve_fraction").split()
VARIED = ("units_per_case elective_cases_per_room workload_growth_rate peak_day_factor "
          "emergency_cases_per_day").split()


def inputs(scenario="expected"):
    """Only the inputs of the project (low, expected or high), no result."""
    b = Book("herat", scenario)
    design_workload.workload(b)
    return {k: b[k] for k in INPUTS}


# [start: day]
def workload(x):
    """All steps from operations to the units of the design day."""
    cases = (x["elective_rooms"] * x["elective_cases_per_room"]
             + x["emergency_cases_per_day"])
    surgery = cases * x["units_per_case"]
    wards = (x["hospital_beds"] * x["bed_occupancy"]
             * x["ward_units_per_occupied_bed"])
    today = surgery + wards + x["other_units_per_day"]
    growth = (1 + x["workload_growth_rate"]) ** x["workload_growth_years"]
    peak = today * growth * x["peak_day_factor"]
    design = peak * (1 + x["emergency_reserve_fraction"])
    return dict(cases=cases, surgery=surgery, wards=wards, today=today,
                growth=growth, year=today * growth, peak=peak, design=design)
# [end: day]


def routes():
    """Units of a mean working day of this hospital, by three routes."""
    x, w = inputs(), workload(inputs())
    days_per_week = read("design", "working_days_per_year") * 7 / 365
    unit = read("design", "sterilization_unit_volume") / 1000
    volume = (w["cases"] * days_per_week * constant("planning_chamber_volume_per_case")
              + x["hospital_beds"] * constant("planning_chamber_volume_per_bed_week"))
    note = volume / unit / days_per_week
    trays = constant("dutch_hospital_trays_per_week") / constant("dutch_hospital_beds") * x["hospital_beds"]
    trays_day = trays / days_per_week
    return dict(days_per_week=days_per_week, volume_week=volume, note=note, model=w["today"],
                trays_week=trays, trays_day=trays_day, tray1=trays_day, tray2=trays_day / 2, tray3=trays_day / 3,
                trays_per_unit_model=trays_day / w["today"], trays_per_unit_note=trays_day / note,
                dutch_load=constant("dutch_hospital_trays_per_week")
                / constant("dutch_hospital_sterilizer_cycles_per_week"),
                dutch_days_in_stock=7 * constant("dutch_hospital_tray_stock") / constant("dutch_hospital_trays_per_week"))


def operations_to_count(half_width, sd=SD_UNITS_PER_CASE, z=1.96):
    return (z * sd / half_width) ** 2


def day_spread(elective_factor=1.0):
    """Mean and variance parts of the units of one working day; the factor changes the planned operations only."""
    x = inputs()
    x["elective_cases_per_room"] *= elective_factor
    w = workload(x)
    p = constant("same_day_cancellation_share")
    elective = x["elective_rooms"] * x["elective_cases_per_room"]
    var_cases = elective * p * (1 - p) + x["emergency_cases_per_day"]
    kind = w["cases"] * SD_UNITS_PER_CASE ** 2                 # operations differ
    number = var_cases * x["units_per_case"] ** 2              # number of operations differs
    rest = w["wards"] + x["other_units_per_day"]               # single requests: Poisson
    return dict(mean=w["today"], var_cases=var_cases, kind=kind, number=number, rest=rest,
                sd=math.sqrt(kind + number + rest))


def beyond(z):
    """Probability that a normal variable lies more than z standard deviations above its mean."""
    return 0.5 * math.erfc(z / math.sqrt(2))


def peak_check(season=1.0, excess=None):
    """How often is the peak-day limit passed, if the first working day has more electives and the week keeps its mean?"""
    if excess is None:
        excess = constant("elective_admission_monday_excess_seven_day_mean")
    limit = day_spread()["mean"] * inputs()["peak_day_factor"]
    one, rest = day_spread(1 + excess), day_spread(1 - excess * FIRST_DAYS / OTHER_DAYS)
    z1, z2 = ((limit - d["mean"] * season) / d["sd"] for d in (one, rest))
    return dict(limit=limit, first=one["mean"] * season, sd_first=one["sd"], other=rest["mean"] * season, sd_other=rest["sd"],
                z1=z1, z2=z2, p1=beyond(z1), p2=beyond(z2), days=FIRST_DAYS * beyond(z1) + OTHER_DAYS * beyond(z2))


def one_percent_level(excess):
    """Units that one working day in a hundred exceeds, over all working days of the year (bisection)."""
    one, rest = day_spread(1 + excess), day_spread(1 - excess * FIRST_DAYS / OTHER_DAYS)
    low, high = day_spread()["mean"], 2 * day_spread()["mean"]
    for _ in range(60):
        mid = (low + high) / 2
        days = sum(n * beyond((mid - d["mean"]) / d["sd"]) for n, d in ((FIRST_DAYS, one), (OTHER_DAYS, rest)))
        low, high = (mid, high) if days > 0.01 * (FIRST_DAYS + OTHER_DAYS) else (low, mid)
    return low


def simulated_days(n, extra=0.0, seed=1):
    """Second route: single operations drawn one by one, no normal curve."""
    rng, x = random.Random(seed), inputs()
    p = constant("same_day_cancellation_share")
    planned = x["elective_rooms"] * x["elective_cases_per_room"] * (1 + extra) / (1 - p)
    shape = (x["units_per_case"] / SD_UNITS_PER_CASE) ** 2
    scale = SD_UNITS_PER_CASE ** 2 / x["units_per_case"]

    def poisson(mean):
        k, left = 0, rng.expovariate(1)
        while left < mean:
            k, left = k + 1, left + rng.expovariate(1)
        return k
    out = []
    for _ in range(n):
        want = int(planned) + (rng.random() < planned % 1)
        cases = sum(rng.random() > p for _ in range(want)) + poisson(x["emergency_cases_per_day"])
        out.append(sum(rng.gammavariate(shape, scale) for _ in range(cases))
                   + poisson(workload(x)["wards"] + x["other_units_per_day"]))
    return out


def capacity(machines):
    """Units that this number of sterilizers can do in a day (chapter 20 gives the loads)."""
    return machines * read("design", "cycles_per_sterilizer_day") * read("design", "units_per_cycle")


def whole_load_capacity(machines):
    """The same, but only complete loads count."""
    return math.floor(machines * read("design", "cycles_per_sterilizer_day")) * read("design", "units_per_cycle")


def whole_loads(machines, revised=False):
    """Complete loads a day; the revised cycle keeps a sterilizer busy a little longer (chapter 19)."""
    a_day = read("design", "cycles_per_sterilizer_day")
    if revised:
        a_day *= read("design", "sterilizer_occupied_time") / read("revised_steam", "sterilizer_occupied_time")
    return math.floor(machines * a_day)


def least_filling(machines, revised=False):
    """Mean filling of the chamber at which these sterilizers just do the design day."""
    return workload(inputs())["design"] / (read("design", "chamber_units") * whole_loads(machines, revised))


def units_per_case_limit(units_a_day):
    """Units per operation at which the design day just equals this capacity."""
    x, w = inputs(), workload(inputs())
    return (units_a_day / (w["design"] / w["today"]) - w["wards"] - x["other_units_per_day"]) / w["cases"]


def years_until(machines, rate=None, cap=None):
    x = inputs()
    first = workload(x)["today"] * x["peak_day_factor"] * (1 + x["emergency_reserve_fraction"])
    return math.log((cap or capacity(machines)) / first) / math.log(1 + (rate or x["workload_growth_rate"]))


def fluid(units, machines, ready=8, dt=1 / 600, usable=1.0):
    """Waiting units against time: a steady stream in, at most `rate` out (`usable`: share of the time that is not lost)."""
    share = read("design", "arrival_profile")
    rate = usable * machines * read("design", "units_per_cycle") * 60 / read("design", "sterilizer_occupied_time")
    t, wait, came, best, area, points = 0.0, 0.0, 0.0, (0.0, 0.0), 0.0, []
    while t < 40:
        new = units * share[int(t)] * dt if t < 24 else 0.0
        came += new
        wait = max(0.0, wait + new - (rate * dt if t >= ready else 0.0))
        t += dt
        area += wait * dt
        if wait > best[1]:
            best = (t, wait)
        if abs(t * 2 - round(t * 2)) < dt:
            points.append((round(t * 2) / 2, came, came - wait))
        if t >= 23 and wait <= 0:
            break
    return dict(rate=rate, time=best[0], most=best[1], longest_wait=best[1] / rate, end=t, area=area,
                mean_wait=area / units, points=points)


def one_at_a_time():
    base, low, high = inputs(), inputs("low"), inputs("high")
    return {k: tuple(workload({**base, k: s[k]})["design"] for s in (low, high)) for k in VARIED}


def together():
    """Root-sum-square of the single effects on the logarithm, and all extremes at once."""
    d, one = workload(inputs())["design"], one_at_a_time()
    down = math.sqrt(sum(math.log(lo / d) ** 2 for lo, _ in one.values()))
    up = math.sqrt(sum(math.log(hi / d) ** 2 for _, hi in one.values()))
    return dict(rss_low=d * math.exp(-down), rss_high=d * math.exp(up),
                low=workload(inputs("low"))["design"], high=workload(inputs("high"))["design"])


def staff(cases, beds):
    """Packing room only: hours a day, people at work, people employed."""
    days_per_week = read("design", "working_days_per_year") * 7 / 365
    hours = (cases * constant("planning_pack_hours_per_case")
             + beds * constant("planning_pack_hours_per_bed_week") / days_per_week)
    present = hours / (SHIFT_HOURS * constant("planning_workstation_use"))
    return dict(hours=hours, present=present,
                employed=present * read("design", "working_days_per_year") / DAYS_PER_YEAR_PER_PERSON)


def loads(units, fill):
    """Loads of the day and sterilizers at work for a given mean filling of the chamber."""
    count = math.ceil(units / (read("design", "chamber_units") * fill) - 1e-9)
    return count, math.ceil(count / read("design", "cycles_per_sterilizer_day"))


def chamber_space(route):
    """Chamber space, in units, that a mean day needs: units / filling, each source with its own filling."""
    r = routes()
    return {"model": r["model"] / read("design", "load_fill_fraction"),
            "note": r["note"] / constant("planning_chamber_filling")}[route]


def write_csv(name, header, rows):
    with open(os.path.join(ROOT, "diagrams", "data", name), "w", encoding="utf-8", newline="\n") as fh:
        out = csv.writer(fh, lineterminator="\n")
        out.writerow(header)
        out.writerows([[f"{v:.5g}" for v in r] for r in rows])


def main():
    x, w = inputs(), workload(inputs())
    lines = ["Units of the sterile service (one unit = 54 L)", ""]
    for name in ("low", "expected", "high"):
        v = workload(inputs(name))
        lines += [f"{name:9s} cases {v['cases']:5.1f} surgery {v['surgery']:6.1f} wards {v['wards']:5.1f} today {v['today']:6.1f}",
                  f"          growth {v['growth']:.4f} year {v['year']:6.1f} peak {v['peak']:6.1f} DESIGN {v['design']:6.1f}"]
    r = routes()
    lines += ["", "Three routes, units per working day"] + [f"  {k:22s}{v:10.3f}" for k, v in r.items()]
    s = day_spread()
    lines += ["", "Spread of one day"] + [f"  {k:22s}{v:10.3f}" for k, v in s.items()]
    for season in (1.0, 1.05):
        lines += [f"Peak limit, season factor {season}"] + [f"  {k:22s}{v:10.4f}" for k, v in peak_check(season).items()]
    low, high = (constant(k) for k in ("elective_admission_highest_day_excess_five_day_mean",
                                       "elective_admission_monday_excess_seven_day_mean"))
    k = peak_check(excess=low)
    lines.append(f"First day only {low:.2f} more: mean {k['first']:.1f} z {k['z1']:.2f} p {k['p1']:.4f} days {k['days']:.2f}")
    lines.append("1 % day over the mean: " + ", ".join(
        f"{e:.2f}: {one_percent_level(e) / s['mean']:.3f}" for e in (0.0, low, high)))
    h = day_spread(5 / 4)
    z = (s["mean"] * x["peak_day_factor"] - h["mean"]) / h["sd"]
    lines.append(f"After a holiday, 5 per room: mean {h['mean']:.1f} sd {h['sd']:.2f} z {z:.2f} p {beyond(z):.3f}")
    lines += ["", "Operations to count for half-width 0.5 0.25 0.1 0.04: "
              + " ".join(f"{operations_to_count(h):.0f}" for h in (0.5, 0.25, 0.1, 0.04))]
    lines += ["", "Machines, units a day, years until the design day passes them (1, 2, 3 %)"]
    for n in (2, 3, 4, 5):
        lines.append(f"  {n} {capacity(n):7.1f} " + " ".join(f"{years_until(n, g):7.2f}" for g in (.01, .02, .03)))
    cap = whole_load_capacity(4)
    lines.append(f"  4 whole loads {cap:.1f}: {years_until(4, cap=cap):.2f} years, units per operation "
                 f"{units_per_case_limit(cap):.3f}, unrounded {units_per_case_limit(capacity(4)):.3f}")
    busy, gap = (read("revised_steam", k) for k in ("sterilizer_occupied_time", "start_interval"))
    lines += ["", f"Whole loads and least filling: first cycle, revised cycle ({busy:.2f} min)"]
    for n in (4, 5, 6, 7):
        lines.append(f"  {n} " + "   ".join(f"{whole_loads(n, r):3d} {least_filling(n, r):.4f}" for r in (False, True))
                     + f"   longest start interval {busy / n:.2f} min")
    cap = whole_loads(4, True) * read("design", "units_per_cycle")
    lines.append(f"  4 revised: {cap:.1f} units a day, units per operation {units_per_case_limit(cap):.3f}")
    starts = 15 * 60 / gap
    lines.append(f"  starts in 15 h, one every {gap:.0f} min: {math.floor(starts)}, with lost time "
                 f"{math.floor(starts * read('design', 'sterilizer_time_efficiency'))}")
    lines += ["", "Waiting units on the design day (fluid model)"]
    for n in (3, 4, 5):
        q = fluid(w["design"], n)
        lines.append(f"  {n} rate {q['rate']:.2f}/h most {q['most']:.1f} at {q['time']:.2f} h, longest wait "
                     f"{q['longest_wait']:.2f} h")
        lines.append(f"    mean wait {q['mean_wait']:.2f} h, empty at {q['end']:.2f} h, mean queue {q['area'] / 16:.1f}")
        q = fluid(w["design"], n, usable=read("design", "sterilizer_time_efficiency"))
        lines.append(f"    with lost time: rate {q['rate']:.2f}/h most {q['most']:.1f} at {q['time']:.2f} h, longest wait "
                     f"{q['longest_wait']:.2f} h")
    lines += ["", "One input at a time, units of the design day"]
    lines += [f"  {k:26s}{lo:7.1f}{hi:7.1f}" for k, (lo, hi) in one_at_a_time().items()]
    lines += ["  " + " ".join(f"{k} {v:.1f}" for k, v in together().items())]
    for label, c in (("today", w["cases"]), ("design year", w["cases"] * w["growth"]), ("design day", w["cases"] * w["design"] / w["today"])):
        p = staff(c, x["hospital_beds"] * c / w["cases"])
        lines.append(f"Packing room {label}: " + " ".join(f"{k} {v:.1f}" for k, v in p.items()))
    lines.append(f"Units in a year: today {w['today'] * 350:.0f}, design year {w['year'] * 350:.0f}")
    lines.append(f"Note route on the design day: {r['note'] * w['design'] / w['today']:.1f} units, "
                 f"{r['note'] * w['design'] / w['today'] / read('design', 'units_per_cycle'):.1f} loads")
    dutch_fill = constant("dutch_hospital_trays_per_week") / constant("dutch_hospital_sterilizer_cycles_per_week") / constant(
        "dutch_hospital_trays_per_chamber")
    for f in (read("design", "load_fill_fraction"), dutch_fill, constant("planning_chamber_filling")):
        lines.append(f"Filling {f:.3f}: {loads(w['design'], f)[0]} loads, {loads(w['design'], f)[1]} sterilizers at work")
    lines.append(f"Chamber space a day: model {chamber_space('model'):.1f}, note {chamber_space('note'):.1f} units")
    write_output(__file__, "a_workload", lines)

    q4, q3 = fluid(w["design"], 4), fluid(w["design"], 3)
    write_csv("ch15-cumulative.csv", ["t", "came", "four"], [p for p in q4["points"] if p[0] >= 6])
    write_csv("ch15-cumulative3.csv", ["t", "three"], [(p[0], p[2]) for p in q3["points"] if p[0] >= 6])
    k = peak_check()
    dens = lambda u, m, d: math.exp(-((u - m) / d) ** 2 / 2) / d / math.sqrt(2 * math.pi)  # noqa: E731
    write_csv("ch15-days.csv", ["u", "usual", "first"],
              [(u, 100 * dens(u, k["other"], k["sd_other"]), 100 * dens(u, k["first"], k["sd_first"])) for u in range(160, 321, 2)])
    first = w["today"] * x["peak_day_factor"] * 1.1
    write_csv("ch15-growth.csv", ["y", "one", "two", "three"],
              [(y, *(first * (1 + g) ** y for g in (.01, .02, .03))) for y in range(0, 21)])
    write_csv("ch15-count.csv", ["n", "half"], [(n, 1.96 * SD_UNITS_PER_CASE / math.sqrt(n)) for n in range(10, 1001, 10)])
    write_csv("ch15-share.csv", ["t", "u"], [(h, w["design"] * v) for h, v in enumerate(read("design", "arrival_profile"))])
    rec = lambda value, unit, note: dict(value=float(f"{value:.5g}"), unit=unit, note=note, tag="computed",  # noqa: E731
                                         source="companion/ch15/ch15_workload.py; from assumed inputs", retrieved="2026-12-25")
    publish("ch15", {
        "units_day_standard_deviation": rec(s["sd"], "units/d", "chance spread of the units of an ordinary working day, today"),
        "units_per_day_planning_note_route": rec(r["note"], "units/d", "mean working day by the archived Scottish example"),
        "design_day_most_waiting_four_machines": rec(q4["most"], "units", "steady-stream model, four sterilizers"),
        "design_day_longest_wait_four_machines": rec(q4["longest_wait"], "h", "steady-stream model, four sterilizers"),
        "years_until_four_machines_are_too_few": rec(years_until(4), "a", "design-day demand passes four sterilizers"),
    })


if __name__ == "__main__":
    main()
