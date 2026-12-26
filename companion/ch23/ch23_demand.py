"""Chapter 23: steam that the sterilizers take, minute by minute, and what is left for the generators.

    python companion/ch23/ch23_demand.py

Independent of companion/design: the energy balance of every steam admission is written again here,
and the results are compared with the published values by the test.
The clock has half-minute steps, because every admission starts and ends on a half minute; the design
tables use whole minutes (step=1) and so cut a pulse into two halves.
"""
from __future__ import annotations

import csv
import os
import sys
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.append(os.path.join(os.path.dirname(HERE), "design"))
from bookdata import ROOT, read, write_output  # noqa: E402
import steam  # noqa: E402

DATA = os.path.join(ROOT, "diagrams", "data")


@lru_cache(None)
def g(key):
    """A number of the running project, by name."""
    v = read("design", key)
    return tuple(v) if isinstance(v, list) else v


def table(name, head, rows):
    with open(os.path.join(DATA, f"ch23-{name}.csv"), "w", encoding="utf-8", newline="\n") as fh:
        csv.writer(fh, lineterminator="\n").writerows([head] + [[f"{x:.5g}" for x in r] for r in rows])


# ---- one cycle: who takes the steam ----------------------------------------------------------
def cycle(c_load=None):
    """Steam (kg) of the four admissions and its split into load, doors and filling."""
    c_load = c_load or g("load_heat_capacity")
    c_door, vol, h_in = g("door_heat_capacity"), g("chamber_volume"), g("supply_enthalpy")
    t_load, t_door, p1 = g("room_temperature"), g("door_start_temperature"), g("pulse_low_pressure")
    steps = [(g("pulse_high_pressure"), g("pulse_approach_fraction"))] * int(g("vacuum_pulses"))
    steps.append((g("exposure_pressure"), 1.0))
    masses, q_load, q_door, fill = [], 0.0, 0.0, 0.0
    a = steam.saturated(p=p1)
    for p2, share in steps:
        b = steam.saturated(p=p2)
        ql, qd = c_load * share * (b.t - t_load), c_door * share * (b.t - t_door)
        t_load, t_door = t_load + ql / c_load, t_door + qd / c_door
        m1, m2 = vol / a.vg, vol / b.vg
        # first law for an open volume: m h_in = change of internal energy + condensate + metal
        cond = (m2 * (b.hg - p2 * b.vg) - m1 * (a.hg - p1 * a.vg) + ql + qd - (m2 - m1) * h_in) / (h_in - b.hf)
        masses.append(m2 - m1 + cond)
        q_load, q_door, fill = q_load + ql, q_door + qd, fill + m2 - m1
        fall = g("retained_condensate_fraction") * cond * b.hfg / (c_load + c_door)
        t_load, t_door = t_load - fall, t_door - fall           # condensate boils off under vacuum
    return dict(masses=masses, q_load=q_load, q_door=q_door, fill=fill, total=sum(masses))


def halves(masses=None):
    """Chamber steam (kg/h) in every half minute of the 56 min a load occupies the sterilizer."""
    m = masses or cycle()["masses"]
    s = [0.0] * 20
    for x in m[:3]:
        s += [0.0] * 5 + [x / 1.5 * 60] * 3
    s += [m[3] / 5 * 60] * 10
    return s + [0.0] * (int(2 * g("sterilizer_occupied_time")) - len(s))


# ---- many cycles -----------------------------------------------------------------------------
def series(starts, machines=4, step=0.5, jackets=True, masses=None):
    """Steam to all sterilizers (kg/h) on a clock of `step` minutes (1 or 0.5) over one day."""
    one = halves(masses)
    if step == 1.0:
        one = [(a + b) / 2 for a, b in zip(one[::2], one[1::2])]
    day = int(1440 / step)
    flow = [0.0] * (day + 4000)
    for s in starts:
        for i, x in enumerate(one):
            flow[int(s / step) + i] += x
    base = g("jacket_steam_flow") * machines if jackets else 0.0
    first = g("sterilizer_day_start") * 60 / step
    return [flow[i] + (flow[i + day] if i < 480 / step else 0) + (base if i >= first else 0) for i in range(day)]


def window(flow, minutes, step=0.5):
    """Highest mean over a window of the given length."""
    n = int(minutes / step)
    total = sum(flow[:n])
    best = total
    for i in range(n, len(flow)):
        total += flow[i] - flow[i - n]
        best = max(best, total)
    return best / n


def shortage(flow, capacity, step=0.5):
    """Largest amount of steam (kg) that must come from stored heat; `capacity` is net of line losses."""
    level = worst = 0.0
    for q in flow:
        level = min(0.0, level + (capacity - q) * step / 60)
        worst = min(worst, level)
    return -worst


def queue_starts(interval, machines=4, rounds=2, first=600):
    """A full waiting room: every machine is loaded again as soon as it is free, `interval` between two starts."""
    free, last, out = [first] * machines, first - 10 ** 6, []
    for _ in range(machines * rounds):
        k = free.index(min(free))
        s = max(free[k], last + interval)
        out.append(s)
        last, free[k] = s, s + int(g("sterilizer_occupied_time"))
    return out


def capacity_needed(flow, reserve, step=0.5):
    """Smallest net capacity (kg/h) with which the shortage does not exceed the reserve."""
    lo, hi = sum(flow) / len(flow), max(flow)
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if shortage(flow, mid, step) > reserve else (lo, mid)
    return hi


def demand_case(name):
    """Shortage (kg) of the low or high demand case with its own schedule, masses and generators."""
    import design_all
    b = design_all.design(scenario=name)
    f = series(b["schedule_start_minutes"], b["sterilizers_duty"], masses=b["steam_pulse_masses"] + [b["steam_heating_mass"]])
    return shortage(f, b["generators_duty"] * b["generator_capacity"] - b["steam_line_condensate"])


def main():
    c = cycle()
    starts = g("schedule_start_minutes")
    day, minute = series(starts), series(starts, step=1.0)
    line = g("steam_line_condensate")
    cap = g("generators_duty") * g("generator_capacity") - line
    heat = c["q_load"] + c["q_door"]
    lines = ["One cycle", f"  masses            {' '.join(f'{x:.3f}' for x in c['masses'])} kg, total {c['total']:.3f}",
             f"  heat to load      {c['q_load']:.0f} kJ", f"  heat to doors     {c['q_door']:.0f} kJ",
             f"  share of doors    {c['q_door'] / heat:.3f}", f"  fill              {c['fill']:.3f} kg",
             f"  jacket, 56 min    {g('jacket_steam_flow') * 56 / 60:.3f} kg",
             f"  peak in heating   {c['masses'][3] / 5 * 60:.1f} kg/h; first pulse {c['masses'][0] / 1.5 * 60:.1f} kg/h", "",
             "Design day (free window, half-minute clock; then whole clock minutes)", f"  sum of peaks      {4 * (c['masses'][0] * 40 + g('jacket_steam_flow')):.1f} kg/h"]
    for w in (1, 2, 5, 10, 15, 30, 60):
        lines.append(f"  highest {w:3d} min mean {window(day, w):7.2f} {window(minute, w, 1.0):7.2f} kg/h")
    lines += [f"  highest flow      {max(day):.1f} kg/h, for half a minute",
              f"  sum of the day    {sum(day) / 120:.1f} kg; with lines {sum(day) / 120 + line * 17:.1f} kg",
              f"  net capacity      {cap:.2f} kg/h", f"  shortage          {shortage(day, cap):.3f} kg; three generators {shortage(day, cap + 40):.3f} kg",
              f"  on whole minutes  {shortage(minute, cap, 1.0):.3f} kg",
              "  smallest gap between two starts "
              f"{min(b - a for a, b in zip(g('schedule_start_minutes'), g('schedule_start_minutes')[1:]))} min"]
    lines += ["", "Queue: interval, highest flow, 15 min mean, shortage, capacity needed"]
    rows = []
    for d in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9.5, 10, 11, 12, 13, 14):
        f = series(queue_starts(d))
        rows.append((d, max(f), window(f, 15), shortage(f, cap), capacity_needed(f, 4.6) + line))
        lines.append(f"  {d:4} {rows[-1][1]:8.1f} {rows[-1][2]:8.1f} {rows[-1][3]:8.2f} {rows[-1][4]:8.1f}")
    table("interval", ["interval", "peak", "quarter", "shortage", "capacity"], rows)
    for n in (2, 3):
        f = series([600] * n)
        lines.append(f"  {n} machines together, others idle: {max(f):.1f} kg/h, shortage {shortage(f, cap):.2f} kg")
    q10 = series(queue_starts(10))
    lines.append(f"  queue 10 min with three generators: shortage {shortage(q10, cap + 40):.2f} kg")
    lines.append(f"  design day, low and high demand: shortage {demand_case('low'):.2f} and {demand_case('high'):.2f} kg")
    # one cycle and the busiest two hours for the figures
    one = halves()
    table("cycle", ["minute", "flow"], [(i / 2 + e, x) for i, x in enumerate(one) for e in (0, 0.4999)])
    table("day", ["hour", "flow"], [((i + e) / 120, day[i]) for i in range(1440, 1680) for e in (0, 0.999)])
    table("hourly", ["hour", "flow"], [(h, sum(day[120 * h:120 * h + 120]) / 120 + (line if h >= 7 else 0)) for h in range(24)])
    left = 0.0
    trace = []
    for i in range(2880):
        left = min(0.0, left + (cap - day[i]) / 120)
        if 1439 <= i < 1680:
            trace.append(((i + 1) / 120, -left))
    table("shortage", ["hour", "short"], trace)
    write_output(__file__, "a_demand", lines)


if __name__ == "__main__":
    main()
