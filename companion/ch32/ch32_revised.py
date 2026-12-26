"""Chapter 32: the start rule of this chapter with the revised cycle (four evacuations).

    python companion/ch32/ch32_revised.py

The balance is the one of ch32_steam.py; only the steam use changes. Revised values: companion/revised_steam.
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "ch20")]
import ch32_steam as S  # noqa: E402
import ch20_schedule as sched  # noqa: E402
from bookdata import read, write_output  # noqa: E402

R = lambda key: read("revised_steam", key)   # noqa: E731
MASSES = R("steam_admission_masses")         # kg: three pulses, then the heating
HEATING = (14.5, 19.5)                       # min after door closing: the fourth evacuation ends at 14.5
JACKET = S.D("jacket_steam_flow")


def chamber_flow(t):
    """kg/h to one chamber in the revised cycle, t in minutes after door closing."""
    for k, m in enumerate(MASSES[:3]):
        if 2.5 + 4 * k <= t < 4 + 4 * k:
            return m / 1.5 * 60
    return MASSES[3] / 5 * 60 if HEATING[0] <= t < HEATING[1] else 0.0


def restart(jackets=4, **rule):
    """ch32_steam.restart with the steam use of the revised cycle."""
    pipes = S.D("steam_line_condensate") if jackets == 4 else R("steam_line_condensate")
    first, S.chamber_flow = S.chamber_flow, chamber_flow
    try:
        return S.restart(base=jackets * JACKET + pipes, **rule)
    finally:
        S.chamber_flow = first


def floor(supply):
    """Lowest generator pressure (kPa) that still gives `supply` after the pipe of the first design."""
    loss = S.D("steam_main_pressure_drop") + S.D("steam_branch_pressure_drop")
    p = 520.0
    for _ in range(60):
        p = supply + loss * S.steam.saturated(p=p).vg / S.steam.saturated(p=S.P_FULL).vg
    return p


def design_day(machines, occupied, wait):
    """Smallest gap (min) between two starts without the start rule; number of starts; how many the rule delays."""
    ready = sched.ready_times(sched.UNITS, sched.PER_LOAD, sched.PROFILE)
    free, ruled = ([math.ceil(s - 1e-9) for s in sched.schedule(ready, machines, occupied, w, sched.FIRST, grid=True)]
                   for w in (0, wait))
    return min(b - a for a, b in zip(free, free[1:])), len(free), sum(b > a for a, b in zip(free, ruled))


def main():
    wait = R("start_interval")
    pulse, heat = chamber_flow(3), chamber_flow(15)
    out = [f"revised cycle {R('cycle_time')} min, occupied {R('sterilizer_occupied_time')} min; four machines: a start every "
           f"{R('sterilizer_occupied_time') / 4:.2f} min",
           f"first pulse {pulse:.1f}, heating {heat:.1f} kg/h; both and five jackets {pulse + heat + 5 * JACKET:.0f} kg/h",
           f"no pulse on a heating from {HEATING[1] - S.FIRST_DRAW:.1f} min on; at {wait:.0f} min together for "
           f"{min(HEATING[1], wait + 4) - max(HEATING[0], wait + 2.5):.1f} min", ""]
    for g in (2, 3):
        out.append(f"{g} generators, interval {wait:.0f} min, five jackets: lowest {restart(5, generators=g, wait=wait)[1]:.0f} kPa")
    s, p, _, _ = restart(4, generators=1, wait=wait, p_start=S.P_START, hours=4)
    out.append("1 generator, 14 min and 780 kPa, four jackets: starts " + " ".join(f"{x:.1f}" for x in s) + f", lowest {p:.0f} kPa")
    out.append(f"generator pressure needed: {floor(400):.0f} kPa for a supply of 400, "
               f"{floor(R('sterilizer_supply_pressure')):.0f} for {R('sterilizer_supply_pressure'):.0f}")
    out.append("")
    for name, k, occupied in (("first", 4, S.D("sterilizer_occupied_time")), ("revised", 5, R("sterilizer_occupied_time"))):
        gap, n, late = design_day(k, occupied, wait)
        out.append(f"{name} design day, {k} machines, {occupied} min: smallest gap without the rule {gap} min; "
                   f"with {wait:.0f} min {late} of {n} starts are later")
    write_output(__file__, "revised", [w for s in out for w in (textwrap.wrap(s, 78) or [""])])


if __name__ == "__main__":
    main()
