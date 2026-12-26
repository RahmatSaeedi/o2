"""Chapter 32: steam pressure while sterilizers restart, and the rule that spaces the starts.

    python companion/ch32/ch32_steam.py

Balance solved:  m_g dh_l/dt = q_g (m_cap - m_out),  pressure from h_l (saturated water, IF97).
"""
from __future__ import annotations

import bisect
import csv
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "design")]
import steam  # noqa: E402
from bookdata import read, write_output  # noqa: E402

D = lambda key: read("design", key)          # noqa: E731
PULSES, HEATING = D("steam_pulse_masses"), D("steam_heating_mass")
CYCLE_STEAM = D("steam_per_cycle_chamber")   # kg, chamber only
BASE = D("sterilizers_duty") * D("jacket_steam_flow") + D("steam_line_condensate")   # kg/h, always there
CAP, WATER, HEAT = D("generator_capacity"), D("generator_water_content"), D("generator_heat_per_kg")
P_FULL, P_FLOOR = D("generator_pressure"), D("generator_pressure_low")
P_START, P_HOLD = 780.0, 520.0               # kPa abs, chosen in this chapter
INTERVAL = 14.0                              # min, proposal of chapter 20; the design input is 10
FIRST_DRAW, LAST_DRAW = 2.5, 17.0            # min after door closing: first pulse opens, heating ends
_P = [150 + 2 * i for i in range(327)]
_H = [steam.saturated(p=p).hf for p in _P]


def water_enthalpy(p):
    return steam.saturated(p=p).hf


def pressure(h):
    i = min(max(bisect.bisect(_H, h), 1), len(_H) - 1)
    return _P[i - 1] + (h - _H[i - 1]) / (_H[i] - _H[i - 1]) * (_P[i] - _P[i - 1])


def reserve(p_low, generators=2, p_high=P_FULL):
    """Steam (kg) given above the heater capacity while the pressure falls to p_low; feed keeps running."""
    return generators * WATER * (water_enthalpy(p_high) - water_enthalpy(p_low)) / HEAT


def chamber_flow(t):
    """kg/h to one chamber, t in minutes after door closing."""
    for k, m in enumerate(PULSES):
        if 2.5 + 4 * k <= t < 4 + 4 * k:
            return m / 1.5 * 60
    return HEATING / 5 * 60 if 12 <= t < 17 else 0.0


def spacing_endless(generators=2):
    """Shortest interval that an endless row of starts allows, min."""
    return CYCLE_STEAM / (generators * CAP - BASE) * 60


def spacing_burst(n, p_low, generators=2):
    """Lower bound for n starts only, with the stored heat used once, min."""
    net = (generators * CAP - BASE) / 60
    return ((n * CYCLE_STEAM - reserve(p_low, generators)) / net - (LAST_DRAW - FIRST_DRAW)) / (n - 1)


# [start: restart]
def restart(n=4, generators=2, wait=0.0, p_start=0.0,
            one_by_one=True, p0=P_FULL, hours=3.0, dt=0.01, base=BASE):
    """n sterilizers ask for a start at t = 0.
    Returns start times, lowest pressure, its time, the record."""
    mass, top = generators * WATER, water_enthalpy(P_FULL)
    h, starts, record, low = water_enthalpy(p0), [], [], (P_FULL, 0.0)
    for i in range(int(hours * 60 / dt)):
        t, p = i * dt, pressure(h)
        if p < low[0]:
            low = (p, t)
        while (len(starts) < n and p >= p_start
               and (not starts or t - starts[-1] >= wait - 1e-9)):
            starts.append(t)
            if one_by_one:
                break
        out = base + sum(chamber_flow(t - s) for s in starts)
        if i % int(0.25 / dt) == 0:
            record.append((t, p, out))
        if p < 250:                     # a sterilizer needs 360: stop
            break
        h = min(top, h + (generators * CAP - out) / 60 * HEAT / mass * dt)
    return starts, low[0], low[1], record
# [end: restart]


def needed_at_generator(p):
    """Pressure the generator must have so that the reducing valve still gets 400 kPa at the peak flow.
    The pipe loss of chapter 25 grows with the specific volume (same mass flow)."""
    loss = D("steam_main_pressure_drop") + D("steam_branch_pressure_drop")
    return D("sterilizer_supply_pressure") + loss * steam.saturated(p=p).vg / steam.saturated(p=P_FULL).vg


def shortest_wait(n=4, p_low=P_FLOOR, step=0.1):
    """Smallest interval from which on every longer one (to 14 min) keeps the pressure above p_low."""
    good = None
    for i in range(int(14 / step), -1, -1):
        if restart(n, wait=i * step, dt=0.02)[1] < p_low:
            return good
        good = i * step
    return good


def design_day(stagger):
    from design_fleet import simulate
    return simulate(D("units_design_day"), D("arrival_profile"), int(D("sterilizers_duty")), int(D("sterilizer_occupied_time")),
                    D("units_per_cycle"), stagger, 7, 480)[0]


def save(name, head, rows):
    with open(os.path.join(ROOT, "diagrams", "data", name), "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows([[f"{x:.3f}" for x in r] for r in rows])


RULES = {"no rule": dict(one_by_one=False), "interval only": dict(wait=INTERVAL),
         "pressure only": dict(p_start=P_START, one_by_one=False),
         "both": dict(wait=INTERVAL, p_start=P_START)}


def main():
    net = (2 * CAP - BASE) / 60
    out = [f"chamber steam of one cycle {CYCLE_STEAM:.3f} kg; base flow {BASE:.2f} kg/h",
           f"steam left for chambers: 2 gen {net:.4f} kg/min, 1 gen {(CAP - BASE) / 60:.4f} kg/min",
           f"water enthalpy 800/780/650/520 kPa: " + " ".join(f"{water_enthalpy(p):.2f}" for p in (800, 780, 650, 520)),
           f"reserve to 650 kPa: 2 gen {reserve(650):.3f} kg, 1 gen {reserve(650, 1):.3f} kg",
           f"reserve to 520 kPa: 2 gen {reserve(520):.3f} kg, 1 gen {reserve(520, 1):.3f} kg",
           f"4 together, 14.5 min: want {4 * CYCLE_STEAM + BASE * 14.5 / 60:.2f} kg, heaters give {80 * 14.5 / 60:.2f}",
           f"endless row: 2 gen {spacing_endless():.2f} min, 1 gen {spacing_endless(1):.2f} min",
           f"burst of 4 (lower bound): {spacing_burst(4, 650):.2f} min",
           f"program: shortest interval for 650 kPa {shortest_wait():.1f} min", "",
           "interval min | lowest pressure kPa | at min"]
    sweep = []
    for w in (0, 2, 4, 6, 7, 8, 9, 10, 11, 12, 14):
        s, p, t, _ = restart(wait=w)
        sweep.append((w, p))
        out.append(f"{w:5.0f} {p:8.0f} {t:8.1f}" + ("  (stopped at 250)" if p < 250 else ""))
    save("ch32-interval.csv", ("wait", "p"), [(i * .25, restart(wait=i * .25, dt=.02)[1]) for i in range(57)])
    out += ["", "rule | generators | starts (min) | lowest kPa | at min"]
    for g in (2, 1):
        for name, rule in RULES.items():
            s, p, t, rec = restart(generators=g, **rule)
            out.append(f"{name:14s} {g}  " + " ".join(f"{x:.1f}" for x in s) + f"  {p:.0f}  {t:.1f}")
            save(f"ch32-rule-{name.split()[0]}{g}.csv", ("t", "p", "out"), [r for r in rec if r[0] <= 90])
    for ps in (700, 740, 760, 780, 790):
        s, p, t, _ = restart(generators=1, wait=INTERVAL, p_start=ps)
        out.append(f"1 gen, start at {ps}: " + " ".join(f"{x:.1f}" for x in s) + f"  lowest {p:.0f}")
    s1, p1, t1, _ = restart(n=1, generators=1)
    out.append(f"one start, one generator: lowest {p1:.0f} at {t1:.1f}")
    out.append(f"one start, two generators: lowest {restart(n=1)[1]:.0f}")
    s, p, t, _ = restart(generators=1, wait=10, p_start=P_START)
    out.append("1 gen, 10 min and 780: " + " ".join(f"{x:.1f}" for x in s) + f"  lowest {p:.0f}")
    out.append(f"generator pressure needed at {P_HOLD:.0f} kPa: {needed_at_generator(P_HOLD):.0f} kPa; volume ratio "
               f"{steam.saturated(p=P_HOLD).vg / steam.saturated(p=P_FULL).vg:.3f}")
    out += ["", "design day, starts by the schedule of chapter 20:"]
    for st in (0, 10):
        s = design_day(st)
        gaps = [b - a for a, b in zip(s, s[1:])]
        out.append(f"start interval {st:2d}: {len(s)} loads, shortest gap {min(gaps)} min, last start {s[-1]}")
    cut = 10.0
    fall = BASE / 60 * cut * HEAT / (2 * WATER)
    p0 = pressure(water_enthalpy(800) - fall)
    out += ["", f"cut of 10 min: {BASE / 6:.2f} kg leaves, {p0:.0f} kPa, back at 780 after "
            f"{2 * WATER * (water_enthalpy(780) - water_enthalpy(p0)) / HEAT / net:.2f} min"]
    s, p, t, _ = restart(p0=p0, **RULES["both"])
    out.append("after the cut: starts " + " ".join(f"{x:.1f}" for x in s) + f", lowest {p:.0f} kPa, "
               f"last door {s[-1] + D('cycle_time'):.0f} min")
    s, p, t, _ = restart(p0=p0, generators=1, **RULES["both"])     # the failed one is shut off; its hot water is not counted
    out.append("same, one generator: starts " + " ".join(f"{x:.1f}" for x in s) + f", lowest {p:.0f} kPa, "
               f"last door {s[-1] + D('cycle_time'):.0f} min")
    one = CYCLE_STEAM - (CAP - BASE) / 60 * (LAST_DRAW - FIRST_DRAW)
    out.append(f"one cycle, one generator: {one:.2f} kg must come from the store; store to 650 {reserve(650, 1):.2f}, "
               f"to 520 {reserve(520, 1):.2f}")
    low = P_HOLD
    for _ in range(50):
        low = needed_at_generator(low)
    out.append(f"lowest generator pressure that still feeds the sterilizer: {low:.0f} kPa")
    out.append("flows to one chamber, kg/h: pulses " + " ".join(f"{chamber_flow(x):.1f}" for x in (3, 7, 11))
               + f", heating {chamber_flow(13):.1f}; first pulse on a heating with four jackets "
               f"{chamber_flow(3) + chamber_flow(13) + BASE - D('steam_line_condensate'):.0f}")
    out.append("masses, kg: pulses " + " ".join(f"{m:.2f}" for m in PULSES) + f", heating {HEATING:.2f}")
    write_output(__file__, "steam", [w for s in out for w in (textwrap.wrap(s, 78) or [""])])


if __name__ == "__main__":
    main()
