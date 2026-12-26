"""Chapter 20: every printed number, every curve, and the values handed to other chapters.

    python companion/ch20/ch20_results.py
"""
import csv
import math
import os
import random
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import ch20_demand as de  # noqa: E402
import ch20_options as op  # noqa: E402
import ch20_schedule as sc  # noqa: E402
from bookdata import publish, read, write_output  # noqa: E402
from ch20_schedule import clock, d  # noqa: E402

U, PR, PER, OCC = sc.UNITS, sc.PROFILE, sc.PER_LOAD, sc.OCCUPIED
READY = op.READY
CUT = 23 * 60 - OCC                          # last start that still ends at 23:00
STOP = (13 * 60, 14 * 60)                    # one-hour stop of all machines
PLAN = {n: sc.schedule(READY, n, OCC, sc.INTERVAL, sc.FIRST, grid=True) for n in (3, 4, 5, 6)}
CAPACITY = d("generators_duty") * d("generator_capacity") - d("steam_line_condensate")


def table(name, header, rows):
    path = os.path.join(ROOT, "diagrams", "data", f"ch20-{name}.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows([[f"{x:.5g}" if isinstance(x, float) else x for x in r] for r in rows])


def steam_day(starts, machines):
    """Minute by minute, as companion/design counts: means over clock minutes."""
    f = de.fleet(de.STEAM, starts, de.JACKET * machines)
    return f, max(f), max(de.moving_mean(f, 15)), de.shortage(f, CAPACITY)


def true_line(name, starts, machines, last=""):
    top, lasts, one, quarter, f = de.true_peaks(starts, machines)
    whole = all(s == int(s) for s in starts)
    clock_minute = f"{steam_day(starts, machines)[1]:6.1f}" if whole else "   -- "
    return (f"{name:26s} {top:6.1f} {lasts:4.1f}  {one:6.1f}  {clock_minute}  {quarter:6.1f}"
            f"  {de.shortage(f, CAPACITY, 0.5):6.2f}  {last}")


def with_intake_closed(t=CUT, machines=4):
    """Loads of the day if units that arrive after t wait for the next morning."""
    amount = sc.arrived(t, U, PR)
    n = sc.loads(amount, PER, 1.0)
    ready = [sc.ready_time(min(PER * k, amount), U, PR) for k in range(1, n + 1)]
    return amount, sc.schedule(ready, machines, OCC, sc.INTERVAL, sc.FIRST)


def a_fleet():
    out = ["value                               this program   companion/design"]
    for k, v in sc.fleet().items():
        w = d(k)
        if isinstance(v, list):
            out.append(f"{k:36s} {'same list' if v == w else 'DIFFERENT':>12s} {len(w):8d} items")
        else:
            out.append(f"{k:36s} {v:12.4f} {w:12.4f}")
    out += ["", "machines needed, not rounded          %.3f" % op.machines_needed(),
            "average road: loads x time / machines  %.0f min" % (d("cycles_design_day") * OCC / 4),
            "filling at which 4 (5) are just enough %.4f %.4f" % tuple(
                U / (n * d("cycles_per_sterilizer_day") * sc.PLACES) for n in (4, 5)),
            "", "Scottish memorandum, capacity 60 V fV T fT / tc, units per machine and day:"]
    for f, u in ((0.5, 0.55), (0.85, 0.55)):
        c = sc.memorandum_capacity(sc.PLACES, f, sc.CLOSE - sc.OPEN, u, sc.CYCLE)
        out.append(f"  fV {f:4.2f} fT {u:4.2f}: {c:6.2f}; machines on the design day {U / c:5.2f},"
                   f" mean day {d('units_per_day_design_year') / c:5.2f}")
    out.append("  this chapter: %.2f units per machine and day" % (d("cycles_per_sterilizer_day") * PER))
    return out


def b_schedule():
    out = ["first loads: ready and start (4 machines)"]
    for k in range(12):
        out.append(f"  {k + 1:3d}  ready {clock(READY[k])}  start {clock(PLAN[4][k])}  out {clock(PLAN[4][k] + OCC)}")
    out.append("last loads")
    for k in range(48, 54):
        out.append(f"  {k + 1:3d}  ready {clock(READY[k])}  start {clock(PLAN[4][k])}  out {clock(PLAN[4][k] + OCC)}")
    out += ["", "machines  last out  largest queue at   mean wait   smallest gap of starts"]
    for n, s in PLAN.items():
        q, t = sc.largest_queue(s, U, PR, PER)
        out.append(f"  {n}       {clock(s[-1] + OCC)}    {q:5.1f} units {clock(t)}   {sc.mean_wait(s, U, PR, PER):5.1f} min"
                   f"   {min(b - a for a, b in zip(s, s[1:])):4.0f} min")
    s0 = sc.schedule(READY, 4, OCC, 0, sc.FIRST, grid=True)
    out.append(f"4 machines without any start interval: same starts = {s0 == PLAN[4]}")
    fluid = sum(max(0.0, U * a - 4 * 60 / OCC * PER) for a in PR)
    out.append(f"queue by hours (arrival - 4 machines): {fluid:.2f} units, plus one load {fluid + PER:.2f}")
    amount, s = with_intake_closed()
    out += ["", f"intake closed at {clock(CUT)}: {len(s)} loads, last out {clock(s[-1] + OCC)}, left for the morning {U - amount:.2f} units"]
    for occ in (OCC, OCC / sc.EFFICIENCY):
        for n in (4, 5):
            s = sc.schedule(READY, n, occ, sc.INTERVAL, sc.FIRST)
            out.append(f"every turnaround {occ:4.1f} min, {n} machines: last out {clock(s[-1] + occ)},"
                       f" queue {sc.largest_queue(s, U, PR, PER)[0]:5.1f}, busy {len(s) * occ / (n * 900):.3f}")
    for n, iv in ((4, 14), (4, 14.5), (5, 14), (5, 14.5)):
        s = sc.schedule(READY, n, OCC, iv, sc.FIRST, grid=True)
        out.append(f"{n} machines, {iv:4.1f} min between starts: last out {clock(s[-1] + OCC)}, queue"
                   f" {sc.largest_queue(s, U, PR, PER)[0]:5.1f}, mean wait {sc.mean_wait(s, U, PR, PER):5.1f}")
    late = [sc.FIRST + 17 * i for i in range(5)]
    out.append(f"tests from 07:00, 60 min each, 17 min apart, machines free at {[clock(x) for x in late]}: "
               f"same starts = {sc.schedule(READY, late, OCC, 14, 0, grid=True) == sc.schedule(READY, 5, OCC, 14, sc.FIRST, grid=True)}"
               f" (5 machines), {sc.schedule(READY, late[:4], OCC, 14, 0, grid=True) == PLAN[4]} (4 machines)")
    out += ["", "a few loads with the three terms: ready, machine free, start before + interval, start"]
    for k in (1, 2, 13, 14, 15, 30, 39, 50, 52, 53):
        s = PLAN[4]
        out.append(f"  {k + 1:3d}  {clock(READY[k])}  {clock(s[k - 4] + OCC) if k >= 4 else ' --  '}"
                   f"  {clock(s[k - 1] + sc.INTERVAL)}  {clock(s[k])}")
    return out


def c_random():
    out = ["one machine, 56 min a load, random arrivals: mean wait in min",
           "  use   formula fixed  simulated   formula exponential  simulated"]
    for u in (0.4, 0.6, 0.8, 0.9):
        out.append(f"  {u:4.2f}   {op.line_wait(u, OCC, 0):8.1f}  {op.simulate_line(u, OCC, 400000, 1):8.1f}"
                   f"        {op.line_wait(u, OCC, 1):8.1f}        {op.simulate_line(u, OCC, 400000, 2, True):8.1f}")
    out += ["", "2000 random design days (sets arrive one by one; delay = mean extra turnaround)",
            "machines  delay  repeated  mean wait  longest wait (90 %)  last out: median  90 %"]
    delay = OCC * (1 / sc.EFFICIENCY - 1)
    for n in (4, 5):
        for dl, rep in ((0, 0), (delay, 0), (delay, 0.03)):
            r = op.random_days(n, dl, rep)
            out.append(f"  {n}      {dl:4.1f}     {100 * rep:2.0f} %    {r['mean_wait']:6.1f}      {r['longest_wait_90']:6.1f}"
                       f"            {clock(r['end_median'])}       {clock(r['end_90'])}")
    out += ["", "the same days with delays, by start interval; right: no start after 22:04",
            "machines interval  repeated  mean wait  last out: median 90 % | left, units: median 90 %; out 90 %"]
    for n, iv, rep in ((4, 10, 0), (4, 14, 0), (4, 14.5, 0), (5, 10, 0), (5, 14, 0), (5, 14.5, 0), (4, 14, 0.03), (5, 14, 0.03)):
        r, c = (op.random_days(n, delay, rep, interval=iv, cut=x) for x in (math.inf, CUT))
        out.append(f"  {n}      {iv:4.1f}    {100 * rep:2.0f} %   {r['mean_wait']:6.1f}   {clock(r['end_median'])}  {clock(r['end_90'])}"
                   f"  |  {c['left_median']:5.1f}  {c['left_90']:5.1f}   {clock(c['end_90'])}")
    r = op.random_days(4, 0, 0, cut=CUT)
    out.append(f"without delays, 4 machines, no start after 22:04: left {r['left_median']:.1f}, {r['left_90']:.1f}")
    close, near = 0.5 * math.exp(-6 / delay), 1 - 0.5 * math.exp(-0.5 / delay)
    out.append(f"loading starts 14 min apart, delay before the door closes: cycle starts < 8 min apart"
               f" {close:.2f}, 8 to 14.5 min apart {near - close:.2f}")
    return out


def d_demand():
    out = ["steam windows of one cycle (min from loading, kg/h): "
           + "; ".join(f"{a:g}-{b:g} {f:.1f}" for a, b, f in de.steam_windows()), "",
           "case                        peak min  peak 15 min  shortage  last out",
           f"  reserve of the generators {d('generator_flash_reserve'):.2f} kg, limit {CAPACITY:.1f} kg/h"]
    f, p, q, m = steam_day(PLAN[4], 4)
    out.append(f"design day, 4 machines       {p:6.1f}    {q:6.1f}     {m:5.2f}    {clock(PLAN[4][-1] + OCC)}")
    out.append(f"  companion/design           {d('steam_peak_minute'):6.1f}    {d('steam_peak_quarter_hour'):6.1f}"
               f"     {d('generator_flash_needed'):5.2f}")
    out.append("  hour means as in companion/design: %s" % all(
        abs(a - b) < 0.002 for a, b in zip(de.hourly(f), d("steam_hourly_profile"))))
    for iv in (10, 14):
        s = sc.schedule(READY, 5, OCC, iv, sc.FIRST, grid=True)
        f, p, q, m = steam_day(s, 5)
        out.append(f"design day, 5 machines, {iv:2d}   {p:6.1f}    {q:6.1f}     {m:5.2f}    {clock(s[-1] + OCC)}")
    for n in (4, 5):
        for iv in (0, 5, 10, 14, 15):
            s = op.after_stop(*STOP, n, iv)
            f, p, q, m = steam_day(s, n)
            out.append(f"stop 13-14 h, {n} mach., {iv:2d}     {p:6.1f}    {q:6.1f}     {m:5.2f}    {clock(s[-1] + OCC)}")
    out += ["", "true flow (half-minute steps, nothing averaged), kg/h:",
            "case                          top lasts  moving   clock  moving   short last",
            "                             kg/h   min   1 min  minute  15 min      kg out"]
    out.append(true_line("design day, 4 machines", PLAN[4], 4, clock(PLAN[4][-1] + OCC)))
    out.append(true_line("design day, 5 machines, 10", PLAN[5], 5, clock(PLAN[5][-1] + OCC)))
    for n in (4, 5):
        for iv in (0, 10, 14, 14.5, 15):
            s = op.after_stop(*STOP, n, iv)
            out.append(true_line(f"from 14 h, {n} mach., {iv}", [x for x in s if x >= STOP[1]], n, clock(s[-1] + OCC)))
    out.append("speed in the main at the true top of 4 machines: %.1f m/s" % (
        d("steam_main_velocity") * de.true_peaks(PLAN[4], 4)[0] / d("steam_main_flow")))
    out.append("")
    for iv in (0, 10, 14):
        f, p, q, m = steam_day([420 + iv * i for i in range(4)], 4)
        out.append(f"4 test cycles from 07:00, {iv:2d} {p:6.1f}    {q:6.1f}     {m:5.2f}    {clock(420 + 3 * iv + OCC)}")
    out += ["", "two loads, start gap (min): exact peak of the pair, kg/h",
            "  " + "  ".join(f"{g}:{de.exact_pair_peak(g):.0f}" for g in range(0, 17, 2)) + f"  14.5:{de.exact_pair_peak(14.5):.0f}",
            "speed in the main at 204 kg/h: %.1f m/s" % (
                d("steam_main_velocity") * steam_day(op.after_stop(*STOP, 5, 10), 5)[1] / d("steam_main_flow")),
            "", "other services, design day, 4 machines: per cycle, top minute, top 15 min, top hour, day"]
    for name, one, unit in (("soft water, L/min", de.WATER, 1), ("vacuum pumps running", de.PUMP, 1),
                            ("electric power, kW", de.POWER, 1)):
        g = de.fleet(one, PLAN[4])
        out.append(f"  {name:22s} {sum(one):7.2f} {max(g):7.2f} {max(de.moving_mean(g, 15)):7.2f} {max(de.hourly(g)):7.2f} {sum(g):9.1f}")
    out.append(f"  mean while busy = one cycle / 14 min: {sum(de.WATER) / 14:.2f} L/min, {sum(de.PUMP) / 14:.2f} pumps, {sum(de.POWER) / 14:.2f} kW")
    out.append(f"  water to the drain per cycle {sum(de.WATER) + d('steam_per_cycle_chamber'):.1f} kg, day {54 * (sum(de.WATER) + d('steam_per_cycle_chamber')) / 1000:.2f} t")
    out.append(f"  steam of 4 test cycles, at most {4 * d('steam_per_cycle_chamber'):.1f} kg = {400 * d('steam_per_cycle_chamber') / d('steam_design_day'):.1f} % of the day")
    return out


def e_options():
    a = op.machine_availability()
    out = [f"availability of one machine {a:.5f}", f"  4 of 4 work {op.at_least(4, 4, a):.4f}; 4 of 5 {op.at_least(4, 5, a):.4f};"
           f" 4 of 6 {op.at_least(4, 6, a):.5f}; chapter 33 with common cause {d('sterilizer_group_availability'):.4f}"]
    s = 5 * 8 / 350
    out.append(f"  one machine out for service {100 * s:.1f} % of the days (8 days a machine in a working year of 350): 4 work {(1 - s) * op.at_least(4, 5, a) + s * op.at_least(4, 4, a):.4f}")
    out += ["", "input: value, machines needed, last out, largest queue | the same"]
    for key, lo, hi in op.BANDS:
        t = [f"{x:5.2f} {op.machines_needed(**{key: x}):5.2f} {clock(op.day_with(4, **{key: x})[0])} {op.day_with(4, **{key: x})[1]:6.1f}" for x in (lo, hi)]
        out.append(f"{key:26s} {t[0]}  | {t[1]}")
    out += ["", "years until 4 (5) machines are just enough: %.1f %.1f" % (op.growth_years(4), op.growth_years(5)),
            "", "steam of one cycle against filling (units: kg, kg/unit)"]
    out += [f"  {u:4.1f}: {op.steam_of_load(u):6.2f} {op.steam_of_load(u) / u:6.2f}" for u in (1, 2, 4, 6.8, 8)]
    out += ["", "places loads duty steam/unit steam/day volume m3 mean wait end with one less, starts/h, end with 14 min; peak without overlap"]
    for k in (1, 2, 3):
        o = op.chamber_option(k)
        out.append(f"  {o['places']:2d}   {o['loads']:4d}  {o['duty']}   {o['steam_unit']:6.2f}  {o['steam_day']:7.0f}  {o['volume']:6.3f}"
                   f"  {o['wait']:6.1f}    {clock(o['end_one_less'])}  {o['starts_per_hour']}  {clock(o['end_14'])}"
                   f"  {o['pulse']:.1f} + {o['duty']} x {o['jacket']:.2f} = {o['pulse'] + o['duty'] * o['jacket']:.1f}")
    q, i, c = op.carriages(PLAN[4])
    out += ["", f"front of the machine wall: 5 machines {op.front_width(5):.2f} m, 6 machines {op.front_width(6):.2f} m",
            f"carriages: waiting {q}, in machines {i}, cooling {c}",
            "  every turnaround 65.9 min: " + "; ".join(f"{n} machines {op.carriages(sc.schedule(READY, n, OCC / sc.EFFICIENCY, iv, sc.FIRST), OCC / sc.EFFICIENCY)}"
                                                       for n, iv in ((4, 10), (5, 14))),
            f"machines needed with filling 0.50 / 0.75: {op.machines_needed(fill=0.5):.2f} / {op.machines_needed(fill=0.75):.2f};"
            f" with 58 min between two loads of a machine {op.machines_needed(occupied=58):.2f}",
            f"loading crew: {54 * d('loading_time') / 60:.1f} h of the day; busiest hour {max(sc.fleet()['schedule_starts_per_hour']) * d('loading_time'):.0f} min"]
    return out


def f_exercises():
    out = ["small clinic (example 1): 60 units, 6 places, filling 0.75, 40 min, 9 h, efficiency 0.8"]
    n = sc.loads(60, 6, 0.75)
    c = sc.machine_capacity(9, 0.8, 40)
    out.append(f"  loads {n}, capacity {c:.2f}, machines {n / c:.3f} -> {sc.duty_machines(n, c)}")
    r = [480, 490, 500, 530, 545, 560]
    for iv in (0, 15):
        s = sc.schedule(r, 2, 50, iv, 480)
        out.append(f"  six loads, 2 machines, 50 min, interval {iv}: {[clock(x) for x in s]}, last out {clock(s[-1] + 50)}")
    out.append("  Friday example: use 0.7, 45 min: wait %.1f; use 0.9: %.1f" % (op.line_wait(0.7, 45, 0), op.line_wait(0.9, 45, 0)))
    out.append("  high case, 7 machines: " + ", ".join(
        f"interval {iv}: last out {clock(x[-1] + OCC)}" for iv in (0, 10, 14)
        for x in [sc.schedule(sc.ready_times(d("units_design_day_high"), PER, PR), 7, OCC, iv, sc.FIRST, grid=True)]))
    out.append("  4 of 6, 3 of 4 with 0.95: %.4f %.4f" % (op.at_least(4, 6, 0.95), op.at_least(3, 4, 0.95)))
    return out


def g_revised():
    """The revised cycle (chapter 19, read from revised_steam) in the relations of this chapter."""
    rs = lambda key: read("revised_steam", key)                                   # noqa: E731
    occ, cap4 = rs("sterilizer_occupied_time"), 60 * sc.HOURS * sc.EFFICIENCY
    first = d("loading_time") + d("evacuation_time")                 # first pulse, from the start of loading
    heat = first + 3 * d("pulse_time") + 3 * d("evacuation_time")        # after the fourth evacuation
    out = [f"occupied {occ:.2f} min; first pulse {first:g}-{first + d('pulse_time'):g}, heating {heat:g}-{heat + d('heating_time'):g} min",
           f"  first pulse meets the heating for {heat - first - d('pulse_time'):g} < gap < {heat + d('heating_time') - first:g} min",
           f"  interval limit of four and five machines {occ / 4:.2f} {occ / 5:.2f} min",
           f"  machines needed {U / PER * occ / cap4:.3f} (54 whole loads: {54 * occ / cap4:.3f});"
           f" filling 0.70, 0.75, 0.80: " + ", ".join(f"{op.machines_needed(fill=x, occupied=occ):.2f}" for x in (.7, .75, .8)),
           "machines  whole loads  least filling  years until too few  interval for these loads"]
    for n in (4, 5, 6, 7):
        whole = math.floor(n * cap4 / occ)
        today = d("units_per_day") * d("peak_day_factor") * (1 + d("emergency_reserve_fraction"))
        out.append(f"  {n}         {whole}          {U / whole / sc.PLACES:.3f}          {math.log(whole * PER / today) / math.log(1 + d('workload_growth_rate')):4.1f}"
                   f"                 {60 * sc.HOURS * sc.EFFICIENCY / whole:.2f}")
    out.append(f"  whole intervals of 14 min in {sc.HOURS:g} h: {math.floor(60 * sc.HOURS / 14)}")
    cut = 23 * 60 - occ
    out.append(f"  last start that ends at 23:00: {clock(math.floor(cut))}; units that arrive later {U - sc.arrived(cut, U, PR):.2f}")
    for n in (4, 5):
        s = sc.schedule(READY, n, occ, 14, sc.FIRST, grid=True)
        out.append(f"  {n} machines, 14 min: last out {clock(s[-1] + occ)}")
    late = [sc.FIRST + 17 * i for i in range(5)]
    for n in (4, 5):
        s = sc.schedule(READY, late[:n], occ, 14, 0, grid=True)
        out.append(f"  morning, {n} machines free 17 min apart: first loads ready {[clock(x) for x in READY[:5]]}, start {[clock(x) for x in s[:5]]}")
    short = de.shortage(de.true_peaks([x for x in op.after_stop(*STOP, 4, 0) if x >= STOP[1]], 4)[4], CAPACITY, 0.5)
    out.append(f"  shortage without a rule / reserve with feed: {short:.1f} /"
               f" {rs('generator_steam_reserve'):.2f} = {short / rs('generator_steam_reserve'):.1f}")
    a5 = rs("morning_steam_after_night")
    a4 = read("ch23", "morning_steam_after_night")
    out.append(f"  morning steam, four and five machines {a4:.1f}, {a5:.1f} kg = {100 * a4 / d('steam_design_day'):.1f}, {100 * a5 / d('steam_design_day'):.1f} % of the first design day")
    return out


def curves():
    table("arrivals", ["h", "arrived"], [(t / 60, sc.arrived(t, U, PR)) for t in range(420, 1441, 10)])
    stairs = [(7.0, 0.0)]
    for k, s in enumerate(PLAN[4]):
        stairs += [(s / 60, min(U, k * PER)), (s / 60, min(U, (k + 1) * PER))]
    table("starts", ["h", "started"], stairs + [(24.0, U)])
    rows = []
    for t in range(420, 1600, 4):
        rows.append([t / 60] + [sc.waiting_units(t, PLAN[n], U, PR, PER) if t < 1440 or n == 3 else 0.0 for n in (3, 4, 5)])
    table("queue", ["h", "three", "four", "five"], rows)
    free, bars = [sc.FIRST] * 4, []
    for s in PLAN[4]:
        i = min(range(4), key=lambda j: free[j])
        free[i] = s + OCC
        bars.append((s / 60, (s + OCC) / 60, i + 1))
    table("gantt", ["a", "b", "m"], bars)
    table("line", ["use", "fixed", "expo"], [(u / 100, op.line_wait(u / 100, OCC, 0) / 60, op.line_wait(u / 100, OCC, 1) / 60) for u in range(0, 94)])
    table("linesim", ["use", "fixed", "expo"], [(u, op.simulate_line(u, OCC, 400000, 1) / 60, op.simulate_line(u, OCC, 400000, 2, True) / 60) for u in (.4, .6, .8, .9)])
    table("pair", ["gap", "peak"], [(g / 10, de.exact_pair_peak(g / 10)) for g in range(0, 181)])
    for iv in (0, 10, 14):
        f = de.half_minutes(op.after_stop(*STOP, 4, iv), de.JACKET * 4)
        table(f"restart{iv}", ["m", "q"], [x for i in range(1680, 1862) for x in ((i / 2 - 840, f[i]), (i / 2 - 839.5, f[i]))])
    f = de.half_minutes(PLAN[4], de.JACKET * 4)
    table("steamday", ["h", "q"], [(i / 120, f[i]) for i in range(840, 2880)])
    f = steam_day(PLAN[4], 4)[0]
    table("steamhour", ["h", "q"], [(h, x) for h, x in enumerate(de.hourly(f)[:24])] + [(24, 0.0)])
    table("services", ["h", "water", "pumps"], [(h, w, p) for h, w, p in zip(
        range(24), de.hourly(de.fleet(de.WATER, PLAN[4])), de.hourly(de.fleet(de.PUMP, PLAN[4])))] + [(24, 0.0, 0.0)])
    delay = OCC * (1 / sc.EFFICIENCY - 1)
    ends = {}
    for n in (4, 5):
        rng = random.Random(20)
        ends[n] = sorted(op.random_day(rng, n, delay, 0)[2] / 60 for _ in range(2000))
    table("ends", ["share", "four", "five"], [((i + 0.5) / 20, ends[4][i], ends[5][i]) for i in range(0, 2000, 20)])
    base = op.machines_needed()
    rows = [(key, op.machines_needed(**{key: lo}), op.machines_needed(**{key: hi})) for key, lo, hi in op.BANDS]
    rows.sort(key=lambda r: abs(r[2] - r[1]))
    table("tornado", ["y", "low", "high"], [(i + 1, a - base, b - base) for i, (_, a, b) in enumerate(rows)])
    print("tornado order, bottom to top:", [r[0] for r in rows])


def hand_over():
    def rec(value, unit, note, source):
        return dict(value=value, unit=unit, note=note, tag="computed", source="companion/ch20: " + source, retrieved="2026-12-25")
    s10, s14 = op.after_stop(*STOP, 5, 10), op.after_stop(*STOP, 4, 14)
    publish("ch20", {
        "steam_peak_minute_five_running": rec(round(steam_day(s10, 5)[1], 2), "kg/h",
            "highest minute when five sterilizers start 10 min apart (restart after a stop, or all five in use)", "ch20_demand"),
        "steam_peak_quarter_hour_five_running": rec(round(steam_day(s10, 5)[2], 2), "kg/h", "highest 15-minute mean of the same case", "ch20_demand"),
        "steam_shortage_five_running": rec(round(steam_day(s10, 5)[3], 3), "kg", "steam taken from the stored heat of the generators in the same case", "ch20_demand"),
        "steam_peak_minute_restart_14_min": rec(round(steam_day(s14, 4)[1], 2), "kg/h", "highest clock-minute mean after a restart with 14 min between starts, four sterilizers; the true flow is 203 for half a minute", "ch20_demand"),
        "steam_peak_instant_design_day": rec(round(de.true_peaks(PLAN[4], 4)[0], 2), "kg/h",
            "true highest steam flow on the design day, half a minute at a time: a first pulse on the last half minute of a heating; the clock-minute mean hides it", "ch20_demand"),
        "steam_peak_instant_duration": rec(de.true_peaks(PLAN[4], 4)[1], "min", "how long that flow lasts each time", "ch20_demand"),
        "start_gap_without_steam_overlap": rec(14.5, "min", "smallest gap at which the steam admissions of two cycles never overlap", "end of heating - start of the first pulse"),
        "last_start_for_shift_end": rec(CUT / 60, "h", "latest start of a load that is out at the end of the shift", "shift end - occupied time"),
        "fill_fraction_for_four": rec(round(U / (4 * d("cycles_per_sterilizer_day") * sc.PLACES), 4), "", "smallest mean filling at which four sterilizers are enough", "units / (4 x capacity x places)"),
    })


def main():
    for name, f in (("a_fleet", a_fleet), ("b_schedule", b_schedule), ("c_random", c_random),
                    ("d_demand", d_demand), ("e_options", e_options), ("f_exercises", f_exercises),
                    ("g_revised", g_revised)):
        print("\n==", name)
        write_output(__file__, name, [x for s in f() for x in (textwrap.wrap(s, 78, subsequent_indent="      ",
                     drop_whitespace=False, break_on_hyphens=False) or [""])])
    curves()
    hand_over()


if __name__ == "__main__":
    main()
