"""Chapter 40: lowest generator pressure when several sterilizers take steam together.

    python companion/ch40/ch40_steam.py

Energy balance of the water in the duty generators, feed water replacing the steam,
heaters at full power:   M dh/dt = Q - W (h_steam - h_feed),   p = Psat at h.
The main and the branches limit the flow:   p1^2 - p2^2 = K_m W^2 + K_b w^2.
"""
from __future__ import annotations

import csv
import functools
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import steam  # noqa: E402
from bookdata import read, write_output  # noqa: E402

DATA = os.path.join(HERE, "..", "..", "diagrams", "data")


@functools.lru_cache(maxsize=None)
def d(key):
    return read("design", key)


P0, P_SUPPLY, P_LOW = d("generator_pressure"), d("sterilizer_supply_pressure"), d("generator_pressure_low")
CAPACITY, WATER = d("generator_capacity"), d("generator_water_content")          # kg/h, kg
S0 = steam.saturated(p=P0)
H_STEAM = S0.hf + 0.99 * S0.hfg                          # dryness 0.99 at the generator outlet
H_FEED = steam.liquid(101.325, d("feed_tank_temperature")).h
Q_ONE = CAPACITY * (H_STEAM - H_FEED) / 3600             # kW into the water without blowdown
K_MAIN = 2 * P0 * d("steam_main_pressure_drop") / d("steam_main_flow") ** 2       # kPa2/(kg/h)2
K_BRANCH = 2 * P0 * d("steam_branch_pressure_drop") / d("steam_branch_flow") ** 2
JACKET, LINE = d("jacket_steam_flow"), d("steam_line_condensate")

_TAB = [(steam.saturated(p=p).hf, p) for p in range(200, 801, 2)]


def fit(lines):
    """Long lines of a result file on two lines."""
    return [w for x in lines for w in (textwrap.wrap(x, 76, subsequent_indent="    ") if len(x) > 76 else [x])]


def pressure_of(h):
    """Saturation pressure (kPa abs) of water with liquid enthalpy h, by linear interpolation."""
    lo, hi = 0, len(_TAB) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if _TAB[mid][0] <= h else (lo, mid)
    (h1, p1), (h2, p2) = _TAB[lo], _TAB[hi]
    return p1 + (h - h1) / (h2 - h1) * (p2 - p1)


def admissions(units=None):
    """Steam (kg) of the three pulses and of heating; units = 0 is an empty chamber with its carriage."""
    if units is None:
        return list(d("steam_pulse_masses")) + [d("steam_heating_mass")]
    v, h_in, keep = d("chamber_volume"), d("supply_enthalpy"), d("retained_condensate_fraction")
    c_load = (units * d("load_steel_per_unit") + d("load_carriage_mass")) * d("steel_heat_capacity") \
        + units * d("load_textile_per_unit") * d("textile_heat_capacity")
    c_door = d("door_heat_capacity")
    tl, td, out = d("room_temperature"), d("door_start_temperature"), []
    lo, hi, share = d("pulse_low_pressure"), d("pulse_high_pressure"), d("pulse_approach_fraction")
    for k, p2 in enumerate([hi] * 3 + [d("exposure_pressure")]):
        a, b = steam.saturated(p=lo), steam.saturated(p=p2)
        f = share if k < 3 else 1.0
        dl, dd = f * (b.t - tl), f * (b.t - td)
        heat = c_load * dl + c_door * dd
        m1, m2 = v / a.vg, v / b.vg
        cond = (m2 * (b.hg - p2 * b.vg) - m1 * (a.hg - lo * a.vg) + heat - (m2 - m1) * h_in) / (h_in - b.hf)
        out.append(m2 - m1 + cond)
        cool = keep * cond * b.hfg / (c_load + c_door)
        tl, td = tl + dl - cool, td + dd - cool
    return out


def phases(masses, load_time=0.0):
    """(minutes, kg) of one cycle from the closed door; steam phases end when their steam is in."""
    seq = [(load_time, 0.0)] if load_time else []
    for m in masses[:3]:
        seq += [(d("evacuation_time"), 0.0), (d("pulse_time"), m)]
    seq += [(d("heating_time"), masses[3])]
    rest = d("cycle_time") - sum(t for t, _ in seq) + load_time
    return seq + [(rest, 0.0)]


# [start: balance]
def follow(starts, generators=2, masses=None, limited=True, step=1.0, minutes=None,
           feed=True, lose=None):
    """March in time. starts: minutes at which the doors close; lose: minute at which one generator stops."""
    seq = phases(masses or admissions())
    n = len(starts)
    index, clock, given = [0] * n, [0.0] * n, [0.0] * n   # phase, s in the phase, kg in the phase
    first_pulse = [0.0] * n
    h, t, trace, end = S0.hf, 0.0, [], (minutes or max(starts) + 40) * 60
    total_water = generators * WATER
    lift = H_STEAM - H_FEED if feed else 0.99 * S0.hfg       # feed valve shut: only evaporation
    while t < end:
        if lose is not None and t >= lose * 60:                  # its hot water is lost with it
            generators, lose = generators - 1, None
            total_water = generators * WATER
        p = pressure_of(h)
        want = [0.0] * n
        for i in range(n):
            if t >= starts[i] * 60 and index[i] < len(seq):
                minutes_, kg = seq[index[i]]
                want[i] = kg / minutes_ * 60 if kg else 0.0          # kg/h
        base = JACKET * d("sterilizers_duty") + LINE
        total, big = sum(want) + base, max(want) + JACKET
        share = 1.0
        if limited:
            need = K_MAIN * total ** 2 + K_BRANCH * big ** 2
            share = min(1.0, math.sqrt(max(p * p - P_SUPPLY ** 2, 0.0) / need))
        flow = share * total
        for i in range(n):
            if t >= starts[i] * 60 and index[i] < len(seq):
                minutes_, kg = seq[index[i]]
                clock[i] += step
                given[i] += share * want[i] * step / 3600
                if (kg and given[i] >= kg - 1e-6) or (not kg and clock[i] >= minutes_ * 60 - 1e-6):
                    if kg and not first_pulse[i]:
                        first_pulse[i] = clock[i] / 60
                    index[i], clock[i], given[i] = index[i] + 1, 0.0, 0.0
        trace.append((t / 60, p, flow, sum(want) + base,
                      math.sqrt(max(p * p - K_MAIN * flow ** 2 - K_BRANCH * (share * big) ** 2, 0.0))))
        h = min(S0.hf, h + (generators * Q_ONE - flow / 3600 * lift) * step / total_water)
        t += step
    low = min(x[1] for x in trace)
    below = [x[0] for x in trace if x[1] < P_LOW]
    return dict(low=low, time_low=next(x[0] for x in trace if x[1] == low), trace=trace,
                peak=max(x[2] for x in trace), wanted=max(x[3] for x in trace),
                pulse=max(first_pulse), below=below[0] if below else None,
                minutes_below=len(below) * step / 60, shortage=shortage(trace, generators),
                far=min(x[4] for x in trace))
# [end: balance]


def shortage(trace, generators):
    """Largest deficit of the running balance capacity - flow, kg."""
    level = worst = 0.0
    step = (trace[1][0] - trace[0][0]) / 60
    for _, _, flow, *_ in trace:
        level = min(0.0, level + (generators * CAPACITY - flow) * step)
        worst = min(worst, level)
    return -worst


def hand_pressure(short, generators=2):
    """Pressure after a shortage, straight from h_min = h_0 - m (h_s - h_w) / M."""
    return pressure_of(S0.hf - short * (H_STEAM - H_FEED) / (generators * WATER))


def allowed_shortage(generators=2):
    return generators * WATER * (S0.hf - steam.saturated(p=P_LOW).hf) / (H_STEAM - H_FEED)


def outage(minutes=10.0, generators=2):
    """Pressure after a power cut in which jackets and pipes still take steam, and minutes until 780 kPa."""
    base = JACKET * d("sterilizers_duty") + LINE
    lift = (H_STEAM - H_FEED) / (generators * WATER)
    h = S0.hf - base * minutes / 60 * lift
    back = (steam.saturated(p=780).hf - h) / lift / (generators * CAPACITY - base) * 60
    return pressure_of(h), back


def floor_pressure(generators=2):
    """Hand value: the fall ends when the pipe passes only what the heaters make, shared by four branches."""
    w = generators * CAPACITY
    return math.sqrt(P_SUPPLY ** 2 + K_MAIN * w ** 2 + K_BRANCH * (w / 4) ** 2)


def main_velocity(flow, p):
    """Velocity (m/s) of saturated steam in the main at the flow (kg/h) and pressure (kPa abs)."""
    area = math.pi / 4 * (d("steam_main_inside_diameter") / 1000) ** 2
    return flow / 3600 * steam.saturated(p=p).vg / area


def warm_up():
    """Steam to warm one cold sterilizer and time for the duty generators."""
    metal = d("chamber_shell_mass") + d("jacket_shell_mass") + 2 * d("door_mass")
    te, tr = d("exposure_temperature"), d("room_temperature")
    heat = metal * d("steel_heat_capacity") * (te - tr)
    one = heat / (d("supply_enthalpy") - steam.saturated(t=te).hf)
    n = d("sterilizers_duty")
    main = d("steam_main_warm_up_condensate") + n * d("steam_branch_warm_up_condensate")
    generator = WATER * (S0.hf - steam.liquid(101.325, tr).h) / Q_ONE / 60
    return metal, heat, one, main, generator, (n * one + main) / (2 * CAPACITY) * 60


def main():
    say = [f"h0 {S0.hf:.2f}  h_steam {H_STEAM:.1f}  h_feed {H_FEED:.1f}  diff {H_STEAM - H_FEED:.1f} kJ/kg",
           f"Q one generator {Q_ONE:.2f} kW; h at {P_LOW:.0f} kPa {steam.saturated(p=P_LOW).hf:.2f}",
           f"allowed shortage, 2 generators {allowed_shortage():.2f} kg, 1 generator {allowed_shortage(1):.2f} kg",
           f"K main {K_MAIN:.3f}, K branch {K_BRANCH:.3f} kPa2/(kg/h)2", ""]
    say.append("case              gen  low kPa  t min  flow  wanted  short  pulse  below at")
    tight = [10.0 * i for i in range(4)]
    usual = [14.0 * i for i in range(4)]
    empty = admissions(0)
    cases = [("one alone", [0.0], 2, None), ("every 14 min", usual, 2, None), ("every 14, empty", usual, 2, empty),
             ("every 10 min", tight, 2, None), ("together", [0.0] * 4, 2, None),
             ("together, 3 gen", [0.0] * 4, 3, None), ("two together", [0.0] * 2, 2, None),
             ("every 14, 1 gen", usual, 1, None), ("every 10, 1 gen", tight, 1, None)]
    traces, rows = {}, {}
    for name, starts, gen, masses in cases:
        r = rows[name] = follow(starts, gen, masses)
        traces[name] = r["trace"]
        at = "-" if r["below"] is None else f"{r['below']:.2f}"
        say.append(f"{name:17s} {gen:3d} {r['low']:8.1f} {r['time_low']:6.1f} {r['peak']:5.0f} {r['wanted']:7.0f}"
                   f" {r['shortage']:6.2f} {r['pulse']:6.2f}  {at}")
    say.append("")
    for name in ("one alone", "every 14 min", "every 10 min"):
        say.append(f"hand: {name}: {hand_pressure(rows[name]['shortage']):.1f} kPa")
    for name, starts in (("every 10 min", tight), ("together", [0.0] * 4)):
        r = follow(starts, feed=False)
        say.append(f"{name}, feed valve shut during the shortage: {r['low']:.1f} kPa")
    r = follow([0.0], 1)
    say.append(f"one sterilizer on one generator: {r['low']:.1f} kPa, shortage {r['shortage']:.2f} kg")
    r = rows["together"]
    say.append(f"together: below {P_LOW:.0f} kPa for {r['minutes_below']:.1f} min")
    big = d("steam_branch_flow")
    for p in (P0, rows["every 10 min"]["low"], P_LOW):
        free = math.sqrt((p * p - P_SUPPLY ** 2 - K_BRANCH * big ** 2) / K_MAIN)
        say.append(f"most flow of the main from {p:.0f} kPa: {free:.0f} kg/h")
    peak = rows["every 10 min"]["wanted"]
    area = math.pi / 4 * (d("steam_main_inside_diameter") / 1000) ** 2
    say.append(f"velocity in the main at {peak:.0f} kg/h: {peak / 3600 * S0.vg / area:.1f} m/s")
    say.append("  at 694 kPa {:.1f}, at 552 kPa {:.1f} m/s".format(main_velocity(peak, 694), main_velocity(peak, 552)))
    u = rows["every 14 min"]["trace"]
    fast = max(u, key=lambda x: x[2] / steam.saturated(p=x[1]).hg * steam.saturated(p=x[1]).vg)
    end = math.sqrt(fast[1] ** 2 - K_MAIN * fast[2] ** 2)
    say.append(f"every 14 min, minute {fast[0]:.2f}: {fast[1]:.0f} kPa, {fast[2]:.0f} kg/h, main start "
               f"{main_velocity(fast[2], fast[1]):.1f}, end {main_velocity(fast[2], end):.1f} m/s ({end:.0f} kPa)")
    for name in ("every 14 min", "every 10 min", "together"):
        say.append(f"lowest pressure before the last reducing valve, {name}: {rows[name]['far']:.0f} kPa")
    low, back = outage()
    say.append(f"power cut of 10 min: {low:.0f} kPa, 780 again after {back:.1f} min")
    say.append(f"floor by hand, together: {floor_pressure():.0f} kPa; 3 generators {floor_pressure(3):.0f} kPa")
    say.append(f"one generator, first pulse alone: {hand_pressure((152 - 40) * 1.5 / 60, 1):.0f} kPa")
    three = follow(usual, 3)
    worst = min((follow(usual, 3, lose=x / 2)["low"], x / 2) for x in range(0, 121))
    say.append(f"three generators, every 14 min: {three['low']:.0f} kPa; one lost at the worst minute "
               f"({worst[1]:.1f}): {worst[0]:.0f} kPa")
    worst = min((follow([0.0], 2, lose=x / 2)["low"], x / 2) for x in range(0, 41))
    say.append(f"two generators, one cycle, one lost at the worst minute ({worst[1]:.1f}): {worst[0]:.0f} kPa")
    need = 4 * sum(admissions()) + (JACKET * 4 + LINE) * 14.5 / 60
    say.append(f"four cycles until minute 17: {need:.1f} kg; 3 generators make {120 * 14.5 / 60:.1f}, "
               f"store {allowed_shortage(3):.1f} kg")
    say.append("spacing min, lowest kPa, shortage kg")
    curve = []
    for gap in [x / 2 for x in range(0, 41)]:
        r = follow([gap * i for i in range(4)], step=1.0)
        curve.append((gap, r["low"], r["shortage"], r["peak"]))
        if gap == int(gap):
            say.append(f"{gap:5.0f} {r['low']:8.1f} {r['shortage']:7.2f}  peak {r['peak']:.0f}")
    metal, heat, one, pipe, tg, tw = warm_up()
    full, none = admissions(), empty
    say += ["", "admissions, full " + " ".join(f"{x:.3f}" for x in full) + f"  sum {sum(full):.2f}",
            "admissions, empty " + " ".join(f"{x:.3f}" for x in none) + f"  sum {sum(none):.2f}",
            f"metal of one sterilizer {metal:.0f} kg, heat {heat / 1000:.1f} MJ, steam {one:.1f} kg",
            f"steam to warm main and branches {pipe:.2f} kg",
            f"one cold generator to 800 kPa: {tg:.0f} min; four sterilizers: {tw:.0f} min more"]
    write_output(__file__, "a_steam", fit(say))
    os.makedirs(DATA, exist_ok=True)
    for name, tag in (("every 14 min", "usual"), ("every 10 min", "tight"), ("together", "together")):
        with open(os.path.join(DATA, f"ch40-{tag}.csv"), "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["t", "p"])
            w.writerows([f"{x[0]:.3f}", f"{x[1]:.2f}"] for x in traces[name][::6])
    with open(os.path.join(DATA, "ch40-spacing.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["gap", "p", "m", "peak"])
        w.writerows([f"{a:.1f}", f"{b:.2f}", f"{c:.3f}", f"{e:.1f}"] for a, b, c, e in curve)


if __name__ == "__main__":
    main()
