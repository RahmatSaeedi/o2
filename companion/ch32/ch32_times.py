"""Chapter 32: sensor check by balance, watchdog, order of the start, end of the day, lists.

    python companion/ch32/ch32_times.py
"""
from __future__ import annotations

import csv
import math
import os
import random
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import steam  # noqa: E402
from bookdata import read, write_output  # noqa: E402

D = lambda key: read("design", key)          # noqa: E731
YEAR = 365.25 * 86400


def frozen_time(net, limit):
    """Hours until the volume balance differs from a frozen level reading by `limit` m3; net flow m3/h."""
    return math.inf if net == 0 else limit / abs(net)


def false_trips(p, n, dt=1.0):
    """Runs of n lost messages per year, each message lost with probability p, one message per dt seconds."""
    return YEAR / dt * p ** n * (1 - p)


def count_runs(p, n, messages, seed=3):
    rng, run, found = random.Random(seed), 0, 0
    for _ in range(messages):
        run = run + 1 if rng.random() < p else 0
        found += run == n
    return found


def heat_up_minutes(t0):
    """One generator from water at t0 to the working pressure at full heat, min."""
    p = D("generator_pressure")
    dh = steam.saturated(p=p).hf - steam.liquid(p, t0).h
    return D("generator_water_content") * dh / D("generator_heat_input") / 60


# [start: path]
def earliest(tasks):
    """tasks: {name: (minutes, [names that must be finished first])} -> {name: finishing time}."""
    done = {}
    def finish(name):                        # noqa: E306
        if name not in done:
            minutes, before = tasks[name]
            done[name] = minutes + max((finish(b) for b in before), default=0.0)
        return done[name]
    for name in tasks:
        finish(name)
    return done
# [end: path]


def morning():
    return {"control check": (5, []), "generators hot": (math.ceil(heat_up_minutes(D("room_temperature"))), ["control check"]),
            "steam main warm": (15, ["generators hot"]), "sterilizer tests": (60 * D("daily_test_time"), ["steam main warm"]),
            "second pass and loop": (20, ["control check"]), "water tests and release": (15, ["second pass and loop"]),
            "pretreatment": (10, ["control check"]), "train to tank": (15, ["pretreatment"])}


def longest_chain(tasks, last):
    done, chain = earliest(tasks), [last]
    while tasks[chain[-1]][1]:
        chain.append(max(tasks[chain[-1]][1], key=done.get))
    return chain[::-1]


def signals():
    with open(os.path.join(HERE, "io_list.csv"), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def clock(minutes):
    return f"{int(minutes) // 60:02d}:{int(minutes) % 60:02d}"


def main():
    day, train = D("permeate_hourly_demand"), D("first_pass_permeate_flow")
    limit = 0.3
    out = ["frozen level reading, limit 0.3 m3:"]
    for name, net in (("train stopped, 13 h", -day[13]), ("train running, 13 h", train - day[13]),
                      ("train running, 20 h", train - day[20]), ("full tank at night", 0.0)):
        t = frozen_time(net, limit)
        out.append(f"  {name:20s} net {net:+.3f} m3/h -> " + ("never" if t == math.inf else f"{60 * t:.0f} min"))
    through, bias, window = train + day[13], 0.01, 4.0
    out.append(f"flow meters 1 percent wrong, {window:.0f} h window: {bias * through * window:.3f} m3 of {through:.3f} m3/h")
    out.append(f"longest window for 0.2 m3: {0.2 / (bias * through):.1f} h")
    out += ["", "watchdog, one message a second, 1 percent lost:"]
    for n in (2, 3, 5, 10):
        out.append(f"  {n:2d} lost in a row: {false_trips(.01, n):.2e} per year")
    out.append(f"  check, p 0.2, n 3: formula {1e6 * .2 ** 3 * .8:.0f}, counted {count_runs(.2, 3, 10 ** 6)}")
    out.append(f"smallest net flow a {window:.0f} h window can find: {limit / window:.3f} m3/h")
    warm = heat_up_minutes(D("room_temperature"))
    out += ["", f"one generator from 22 C: {warm:.1f} min; from 90 C: {heat_up_minutes(90):.1f} min"]
    tasks = morning()
    done = earliest(tasks)
    for k, v in done.items():
        out.append(f"  {k:24s} takes {tasks[k][0]:3.0f}, ends at {v:4.0f} min")
    chain = longest_chain(tasks, "sterilizer tests")
    out.append("longest chain: " + " > ".join(chain))
    first = 480
    out.append(f"first load 08:00 -> begin {clock(first - done['sterilizer tests'])}; "
               f"dialysis 06:00 -> begin {clock(360 - done['water tests and release'])}")
    s, occ = D("schedule_start_minutes"), D("sterilizer_occupied_time")
    late = [x for x in s if x + occ > 60 * D("sterilizer_day_end")]
    out += ["", "loads still in a machine at 23:00: " + ", ".join(f"{clock(x)} to {clock(x + occ)}" for x in late)]
    k = D("cycle_time")
    out.append(f"four restarts, 14 min apart: {3 * 14 + k:.0f} min; one after another in one machine {4 * k:.0f}")
    rows = signals()
    kinds = ("AI", "DI", "AO", "DO", "COM")
    tot = {q: sum(int(r["count"]) for r in rows if r["type"] == q) for q in kinds}
    out += ["", "signals of the central controller: " + ", ".join(f"{q} {tot[q]}" for q in kinds)
            + f"; wired {sum(tot[q] for q in kinds[:4])}"]
    out.append("with 20 percent spare: " + ", ".join(f"{q} {math.ceil(1.2 * tot[q])}" for q in kinds[:4]))
    mode = {"sterilizer": (5, 6), "generator": (3, 4), "train": (2, 5), "second pass": (2, 4), "loop": (1, 5)}
    n = math.prod(m ** c for c, m in mode.values())
    out.append(f"mode combinations: {n}")
    write_output(__file__, "times", [w for s in out for w in (textwrap.wrap(s, 78, drop_whitespace=False) or [""])])


if __name__ == "__main__":
    main()
