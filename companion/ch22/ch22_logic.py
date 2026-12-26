"""Chapter 22: the sequence of one sterilizer, tested state by state and with whole histories.

    python companion/ch22/ch22_logic.py
"""
from __future__ import annotations

from collections import Counter
import itertools
import math
import os
import random
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read, write_output  # noqa: E402

STATES = ("ready", "lock", "evacuate", "pulse", "heat", "hold", "exhaust", "down", "dry", "air", "passed",
          "abort", "failed")
INPUTS = ("load_locked", "sterile_locked", "services", "sensors_agree",                   # must be true in a cycle
          "pressure_high", "jacket_low", "air_detected", "stop",                          # must be false in a cycle
          "low_reached", "top_reached", "in_band", "pulses_done", "time_done", "timeout", "no_pressure",
          "start", "key")
WELL = {"load_locked": True, "sterile_locked": True, "services": True, "sensors_agree": True}
HOLD = 240                                        # s, holding time
ACTIVE = STATES[1:10]                             # states in which a cycle runs
VENTING = 0.5                                     # min, direct vent to room pressure, for the figure (assumed)
DOOR_RULE = "one door free while the other is not closed and locked"


# [start: next]
def next_state(s, i):
    """One scan of the sequence; i holds the seventeen two-valued inputs."""
    if s in ACTIVE:
        locked = i["load_locked"] and i["sterile_locked"] or s == "lock"
        well = locked and i["services"] and i["sensors_agree"]
        # stop: the button, or a restart after a power failure
        fault = i["pressure_high"] or i["jacket_low"] or i["stop"] or i["timeout"]
        if fault or not well:
            return "abort"
    if s == "ready" and i["start"] and not i["stop"]:
        return "lock" if i["services"] and i["no_pressure"] and not i["jacket_low"] else s
    if s == "lock" and i["load_locked"] and i["sterile_locked"]:
        return "evacuate"
    if s == "evacuate" and i["low_reached"]:
        return "pulse"
    if s == "pulse" and i["top_reached"]:
        return "heat" if i["pulses_done"] else "evacuate"
    if s == "heat" and i["in_band"]:      # the holding timer starts at zero here
        return "abort" if i["air_detected"] else "hold"
    if s == "hold" and (not i["in_band"] or i["air_detected"]):
        return "abort"                    # a broken holding time is not repaired
    if s == "hold" and i["time_done"]:
        return "exhaust"
    if s == "exhaust" and i["no_pressure"]:
        return "down"                     # first the vent, then the pump
    if s == "down" and i["low_reached"]:
        return "dry"
    if s == "dry" and i["time_done"]:
        return "air"
    if s == "air" and i["no_pressure"]:
        return "passed"
    if s == "abort" and i["no_pressure"]:
        return "failed"
    if s in ("passed", "failed") and i["key"] and not i["start"]:
        if i["no_pressure"] and i["sterile_locked"]:
            return "ready"                # unloaded, confirmed by a named person
    return s
# [end: next]


# [start: outputs]
def outputs(s, i):
    free = i["no_pressure"]
    return {"steam": s in ("pulse", "heat", "hold"), "vacuum": s in ("evacuate", "down", "dry"),
            "vent": s in ("exhaust", "abort", "failed"), "air": s in ("air", "passed", "ready"),
            "door_load": s in ("ready", "failed") and free and i["sterile_locked"],
            "door_sterile": s == "passed" and free and i["load_locked"],
            "seal": s in ACTIVE or s == "abort", "alarm": s in ("abort", "failed")}
# [end: outputs]


def supplier_next(s, i):
    """The program of the scene: a dip in the holding phase only stops the timer."""
    after = next_state(s, i)
    if s == "hold" and after == "abort" and next_state(s, i | {"in_band": True}) != "abort":
        return "hold"
    return after


def first_next(s, i):
    """Our first version: "ready" after an accepted cycle without a look at the sterile door,
    and a start without a look at the jacket."""
    if s == "ready":
        return next_state(s, i | {"jacket_low": False})
    return next_state(s, i | {"sterile_locked": True}) if s in ("passed", "failed") else next_state(s, i)


def first_outputs(s, i):
    """Our first version: a door is released without a look at the other door."""
    return outputs(s, i | {"load_locked": True, "sterile_locked": True})


def broken_rules(before, after, i, out):
    o, found = out(after, i), []
    well = (all(i[k] for k in WELL) and not i["pressure_high"] and not i["jacket_low"] and not i["stop"])
    if o["steam"] and not well:
        found.append("steam without its conditions")
    if o["steam"] and i["jacket_low"]:
        found.append("chamber steam without jacket pressure")
    if o["steam"] and (o["vacuum"] or o["vent"] or o["air"]):
        found.append("steam with an outlet or air open")
    if (o["door_load"] or o["door_sterile"]) and not (i["no_pressure"] and (o["vent"] or o["air"])):
        found.append("door free with pressure or without an open way to the room")
    if o["door_load"] and o["door_sterile"]:
        found.append("both doors free")
    if o["door_load"] and not i["sterile_locked"] or o["door_sterile"] and not i["load_locked"]:
        found.append(DOOR_RULE)
    if o["door_sterile"] and after != "passed":
        found.append("sterile door free without a passed cycle")
    if before in ("abort", "failed") and after == "passed":
        found.append("failed cycle passed")
    return found


def every_case(step, out=outputs):
    """All states with all combinations of the inputs: number of cases, and each broken rule with its count."""
    n, bad, known = 0, Counter(), {}
    for bits in itertools.product((False, True), repeat=len(INPUTS)):
        i = dict(zip(INPUTS, bits))
        used = bits[:8] + bits[14:15]                 # the only inputs that the rules look at: saves time
        for s in STATES:
            n += 1
            after = step(s, i)
            if (s, after, used) not in known:
                known[s, after, used] = broken_rules(s, after, i, out)
            if known[s, after, used]:
                bad.update(known[s, after, used])
    return n, bad


# [start: histories]
def history(step, rng, dips=0.5):
    """One simulated cycle of the holding phase, second by second.
    Returns (passed, longest unbroken time in the band, a dip was drawn). No equilibration time here."""
    s, timer, run, best, sec = "hold", 0, 0, 0, 0
    dip = rng.randrange(HOLD) if rng.random() < dips else None
    length = rng.randrange(1, 90)
    base = dict.fromkeys(INPUTS, False) | WELL
    while s == "hold" and sec < 2 * HOLD:
        inside = dip is None or not dip <= sec < dip + length
        timer += inside
        run = run + 1 if inside else 0
        best = max(best, run)
        s = step(s, base | {"in_band": inside, "time_done": timer >= HOLD})
        sec += 1
    return s == "exhaust", best, dip is not None
# [end: histories]


def examine_histories(step, trials, seed=4):
    """Passed; passed with less than 240 unbroken seconds; dips drawn; stopped although 240 s followed the dip."""
    rng, wrong, passed, dips, strict = random.Random(seed), 0, 0, 0, 0
    for _ in range(trials):
        state = rng.getstate()
        ok, best, dip = history(step, rng)
        passed, dips = passed + ok, dips + dip
        wrong += ok and best < HOLD
        if not ok:
            again = random.Random()
            again.setstate(state)
            strict += history(supplier_next, again)[1] >= HOLD
    return passed, wrong, dips, strict


def normal_cycle(step=next_state):
    base = dict.fromkeys(INPUTS, False) | WELL
    n = read("design", "vacuum_pulses")
    path = [{"start": True, "no_pressure": True}, {}]
    for k in range(n):
        path += [{"low_reached": True}, {"top_reached": True, "pulses_done": k == n - 1}]
    path += [{"in_band": True}, {"in_band": True}, {"in_band": True, "time_done": True}, {"no_pressure": True},
             {"low_reached": True}, {"time_done": True}, {"no_pressure": True}, {"no_pressure": True, "key": True}]
    s, seen = "ready", ["ready"]
    for change in path:
        s = step(s, base | change)
        if s != seen[-1]:
            seen.append(s)
    return seen


def evacuation_time(p1, p2, pump):
    """Minutes to pump the chamber from p1 to p2 with a constant suction flow (m3/h)."""
    return 60 * read("design", "chamber_volume") / pump * math.log(p1 / p2)


def profile():
    """Pressure of the chamber through the cycle, minutes and kPa absolute, for the figure."""
    g = lambda k: read("design", k)                                                       # noqa: E731
    lo, hi, top, pat = g("pulse_low_pressure"), g("pulse_high_pressure"), 317.8, g("atmospheric_pressure")
    t, p, out = 0.0, pat, [(0.0, pat)]
    steps = [(g("evacuation_time"), lo, 1), (g("pulse_time"), hi, 0)] * g("vacuum_pulses")
    steps += [(g("heating_time"), top, 0), (g("exposure_time"), top, 0), (VENTING, pat, 1),
              (g("exhaust_time") - VENTING, lo, 1),
              (g("drying_time"), lo, 0), (g("air_time"), pat, 0)]
    for minutes, end, falling in steps:
        for k in range(1, 11):
            x = k / 10
            out.append((t + x * minutes, p * (end / p) ** x if falling else p + (end - p) * x))
        t, p = t + minutes, end
    return out


def main():
    n, bad = every_case(next_state)
    _, bad2 = every_case(supplier_next)
    _, bad3 = every_case(first_next, first_outputs)
    doors = bad3.pop(DOOR_RULE)
    lines = [f"states {len(STATES)}, inputs {len(INPUTS)}: cases {n} = {len(STATES)} x 2^{len(INPUTS)}",
             f"broken rules, our program: {sum(bad.values())}; supplier's program: {sum(bad2.values())}",
             f"our first version: old rules {sum(bad3.values())}; with the rule about the other door {doors}"]
    for name, step in (("ours", next_state), ("supplier", supplier_next)):
        p, w, d, more = examine_histories(step, 2000)
        lines.append(f"{name}: 2000 histories, {d} with a dip, passed {p}, passed with a broken holding time {w}; "
                     f"stopped although 240 s would follow {more}")
    lines.append("normal cycle: " + " ".join(normal_cycle()))
    pump, lo, hi = 60.0, read("design", "pulse_low_pressure"), read("design", "pulse_high_pressure")
    pat = read("design", "atmospheric_pressure")
    big = read("revised_steam", "vacuum_pump_flow")
    t1, t2 = evacuation_time(pat, lo, pump), evacuation_time(hi, lo, pump)
    lines += [f"evacuation with {pump:.0f} m3/h: first {t1:.2f} min, later {t2:.2f} min",
              f"later evacuation with the needed 50.652 m3/h: {evacuation_time(hi, lo, 50.652):.2f} min; for 2.5 min "
              f"{pump * t2 / 2.5:.1f} m3/h",
              f"time limit 3.5 min: pump may fall to {pump * t2 / 3.5:.1f} m3/h = {100 * t2 / 3.5:.0f} % of 60",
              f"revised pump {big:.0f} m3/h: later evacuation {evacuation_time(hi, lo, big):.2f} min (constant suction); "
              f"same least suction = {100 * pump * t2 / 3.5 / big:.0f} % of it",
              f"cost of one failed cycle: {read('design', 'steam_per_cycle')} kg steam, {read('design', 'cycle_time')} min"]
    write_output(__file__, "b_logic", [w for x in lines for w in textwrap.wrap(x, 78, subsequent_indent="    ")])

    with open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data", "ch22-cycle.csv"), "w",
              encoding="utf-8", newline="\n") as fh:
        fh.write("t,p\n" + "".join(f"{t:.3f},{p:.2f}\n" for t, p in profile()))


if __name__ == "__main__":
    main()
