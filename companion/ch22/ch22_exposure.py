"""Chapter 22, lesson on the exposure phase: what a 60 s loss of steam does, and what the timers say.

    python companion/ch22/ch22_exposure.py
"""
from __future__ import annotations

import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read, write_output  # noqa: E402
from steam import p_sat, saturated, t_sat  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
T_LOW, T_HIGH = 134.0, 137.0
SET = 135.5                       # set-point, C
BLEED = 6.0                       # kg/h of steam through the drain bleed (assumed)
UA = 0.60                         # kW/K, steam to the heavy metal that is still colder, mainly the doors (assumed)
T_LOAD0 = 130.0                   # C, mean temperature of this metal at the start (assumed)
TAU = 5.0                         # s, time constant of the drain sensor (assumed)
OUT_FROM, OUT_FOR = 150.0, 60.0   # s, control air lost (the scene of the chapter)
GUARD = 0.47                      # C, expanded uncertainty of the drain temperature
EQUILIBRATION = 15.0              # s, limit for a usable space up to 800 L (shtm0101c); ours is 432 L
SWING = 0.50                      # C, control deviation allowed to each side (assumed)


def density_slope(t):
    return (1 / saturated(t=t + .5).vg - 1 / saturated(t=t - .5).vg)      # kg/(m3 K)


# [start: dip]
def simulate(seconds, dt=0.1, outage=(OUT_FROM, OUT_FOR), start=134.0):
    """Chamber of saturated steam: V (d rho/dT) dT/dt = supply - bleed - condensation.

    Returns rows (time, true temperature, sensor temperature, steam supplied kg/h)."""
    v = read("design", "chamber_volume")
    heat = read("design", "load_heat_capacity") + read("design", "door_heat_capacity")
    most = read("design", "steam_peak_flow_sterilizer") - read("design", "jacket_steam_flow")
    t, seen, load, rows = start, start, T_LOAD0, []
    for i in range(int(round(seconds / dt)) + 1):
        now = i * dt
        q = max(0.0, UA * (t - load))                                     # kW into load and doors
        lost = BLEED / 3600 + q / saturated(t=t).hfg                      # kg/s
        closed = outage and outage[0] <= now < outage[0] + outage[1]
        want = lost + 0.02 * (SET - t)                                    # valve follows the pressure
        supply = 0.0 if closed else min(max(want, 0.0), most / 3600)
        rows.append((now, t, seen, 3600 * supply))
        t += (supply - lost) / (v * density_slope(t)) * dt
        load += q / heat * dt
        seen += (t - seen) / TAU * dt
    return rows
# [end: dip]


# [start: timers]
def timers(samples, step, limit=T_LOW):
    """For temperatures taken every `step` seconds: time above the limit, added up, and
    the longest unbroken time above it."""
    total = run = best = 0.0
    for a, b in zip(samples, samples[1:]):
        if a >= limit and b >= limit:
            total, run = total + step, run + step
            best = max(best, run)
        else:
            run = 0.0
    return total, best
# [end: timers]


def lethal_minutes(samples, step):
    ref, z = constant("lethality_reference_temperature"), constant("lethality_reference_z_value")
    rate = [10 ** ((x - ref) / z) for x in samples]
    return sum((a + b) / 2 * step / 60 for a, b in zip(rate, rate[1:]))


def heat_at(when):
    """kW into the colder metal, `when` seconds after the start."""
    load, dt = T_LOAD0, 0.1
    heat = read("design", "load_heat_capacity") + read("design", "door_heat_capacity")
    for _, t, _, _ in simulate(when, dt):
        q = UA * (t - load)
        load += q / heat * dt
    return q


def longest_cut(limit, column):
    """Longest whole number of seconds without steam that keeps the true (1) or the shown (2) temperature at the limit."""
    good, bad = 1, 60
    while bad - good > 1:
        n = (good + bad) // 2
        low = min(r[column] for r in simulate(OUT_FROM + n + 20, outage=(OUT_FROM, n)) if r[0] > OUT_FROM)
        good, bad = (n, bad) if low >= limit else (good, n)
    return good


def mmss(s):
    return f"{int(s // 60)}:{int(s % 60):02d}"


def main():
    rows = simulate(400)
    every = [r for i, r in enumerate(rows) if i % 10 == 0]                # 1 s record
    seen = [r[2] for r in every]
    end = next(n for n in range(2, len(seen)) if timers(seen[:n], 1.0)[0] >= 240)
    rec = seen[:end]
    first = next(i for i in range(150, end) if rec[i] < T_LOW)
    back = next(i for i in range(first, end) if rec[i] >= T_LOW)
    low = min(range(end), key=lambda i: rec[i])
    s = saturated(t=135)
    v = read("design", "chamber_volume")
    q0 = UA * (135.5 - T_LOAD0)
    usable = 1000 * v * read("design", "chamber_volume_use")
    lines = [f"rho_g(135) = {1 / s.vg:.4f} kg/m3; slope {density_slope(135):.4f} kg/(m3 K); V slope {v * density_slope(135):.4f} kg/K",
             f"steam in the chamber at 135 C: {v / s.vg:.3f} kg; h_fg {s.hfg:.0f}",
             f"rate from bleed alone {-BLEED / 60 / (v * density_slope(135)):.2f} C/min",
             f"heat into the colder metal ({T_LOAD0} C at the start): {q0:.2f} kW at first, {heat_at(150):.2f} kW at 150 s",
             f"usable space {usable:.0f} L of {1000 * v:.0f} L: equilibration limit {EQUILIBRATION:.0f} s"]
    a, b = rows[1500], rows[1600]
    lines += [f"true T at 150 s {a[1]:.2f}, at 160 s {b[1]:.2f}: {(b[1] - a[1]) * 6:.2f} C/min; at 210 s {rows[2100][1]:.2f}",
              f"sensor lowest {rec[low]:.2f} C at {mmss(low)}; true lowest {min(r[1] for r in rows[:end * 10]):.2f}",
              f"sensor under 134 from {mmss(first)} to {mmss(back)}: {back - first} s; screen says 4:00 at {mmss(end - 1)}"]
    for lim in (T_LOW, T_LOW + GUARD):
        tot, best = timers(rec, 1.0, lim)
        lines.append(f"limit {lim:.2f}: added {mmss(tot)} ({tot:.0f} s), longest unbroken {mmss(best)} ({best:.0f} s)")
    _, best = timers(rec, 1.0, T_LOW + GUARD)
    lines.append(f"longest proved holding time after {EQUILIBRATION:.0f} s equilibration: {mmss(best - EQUILIBRATION)} = {(best - EQUILIBRATION) / 60:.2f} min")
    lines.append("one-minute print: " + " ".join(f"{mmss(60 * i)}={rec[60 * i]:.1f}" for i in range(5)))
    lines += [f"F0 of the record at the drain {lethal_minutes(rec, 1):.0f} min; lethal rate at 134 {10 ** 1.29:.2f}, at {rec[low]:.2f} "
              f"{10 ** ((rec[low] - 121.1) / 10):.1f}",
              f"F0 of 4 min at 134: {4 * 10 ** 1.29:.0f}"]
    lo, hi = T_LOW + GUARD + SWING, T_HIGH - GUARD - SWING
    pat = read("design", "atmospheric_pressure")
    lines += [f"set-point between {lo:.2f} and {hi:.2f}, middle {(lo + hi) / 2:.2f}",
              f"P_sat at set {p_sat(SET):.1f} kPa abs = {p_sat(SET) - pat:.1f} gauge; at 137: {p_sat(137):.1f}",
              f"alarm high on the display {T_HIGH - GUARD:.2f}; trip 350 kPa abs = {t_sat(350):.2f} C = {350 - pat:.1f} gauge",
              f"design pressure {1000 * read('design', 'chamber_design_pressure'):.0f} gauge = {300 + pat:.1f} abs = {t_sat(300 + pat):.1f} C",
              f"supply {read('design', 'sterilizer_supply_pressure')} abs = {read('design', 'sterilizer_supply_pressure') - pat:.1f} gauge in Herat, "
              f"{read('design', 'sterilizer_supply_pressure') - read('design', 'atmospheric_pressure_kabul'):.1f} in Kabul",
              f"generator {read('design', 'generator_pressure')} abs = {read('design', 'generator_pressure') - pat:.1f} gauge",
              f"longest cut of the steam: true T stays at 134: {longest_cut(134.0, 1)} s; sensor stays at 134.5: "
              f"{longest_cut(134.5, 2)} s",
              f"exposure needed for a proof of 240 s: {mmss(240 + EQUILIBRATION)}"]
    write_output(__file__, "c_exposure", [w for s in lines for w in textwrap.wrap(s, 78, subsequent_indent="    ")])
    with open(os.path.join(DATA, "ch22-dip.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("t,true,seen,total,run\n")
        tot = run = 0.0
        for i in range(end):
            if i:
                ok = rec[i] >= T_LOW and rec[i - 1] >= T_LOW
                tot, run = tot + ok, (run + 1 if ok else 0.0)
            fh.write(f"{i / 60:.4f},{every[i][1]:.3f},{rec[i]:.3f},{tot / 60:.4f},{run / 60:.4f}\n")
    with open(os.path.join(DATA, "ch22-minute.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("t,seen\n" + "".join(f"{i},{rec[60 * i]:.3f}\n" for i in range(5)))


if __name__ == "__main__":
    main()
