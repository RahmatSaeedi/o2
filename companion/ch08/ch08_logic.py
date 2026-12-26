"""Chapter 8, lessons on sequences, protection and alarms.

    python companion/ch08/ch08_logic.py
"""
from __future__ import annotations

import itertools
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402

STATES = ("ready", "heat", "hold", "cool", "done", "fault")
INPUTS = ("start", "level_ok", "lid_closed", "sensor_ok", "hot_enough", "too_hot", "time_done", "cooled")


# [start: states]
def next_state(state, i):
    """One scan of the sequence of the test vessel; i holds the eight inputs."""
    cold = i["cooled"] and i["sensor_ok"]               # a failed sensor cannot say "cold"
    healthy = i["level_ok"] and i["lid_closed"] and i["sensor_ok"] and not i["too_hot"]
    if state in ("heat", "hold") and not healthy:
        return "fault"
    if state == "ready" and i["start"] and healthy:
        return "heat"
    if state == "heat" and i["hot_enough"]:
        return "hold"
    if state == "hold" and not i["hot_enough"]:
        return "heat"                                   # the hold time starts again
    if state == "hold" and i["time_done"]:
        return "cool"
    if state == "cool" and cold:
        return "done"
    if state in ("done", "fault") and cold and not i["start"]:
        return "ready"
    return state


def outputs(state, i):
    return {"heater": state in ("heat", "hold"), "vent": state in ("cool", "fault"),
            "lid_free": state in ("ready", "done") and i["cooled"] and i["sensor_ok"]}
# [end: states]


def faulty_next(state, i):
    """The same program with one condition forgotten: water level during the hold."""
    j = dict(i, level_ok=True) if state == "hold" else i
    return next_state(state, j)


def trusting_next(state, i):
    """A program that believes the input "cooled" even when the sensor has failed."""
    if state == "cool" and i["cooled"]:
        return "done"
    if state in ("done", "fault") and i["cooled"] and not i["start"]:
        return "ready"
    return next_state(state, i)


def trusting_outputs(state, i):
    return outputs(state, i) | {"lid_free": state in ("ready", "done") and i["cooled"]}


def broken_rules(after, i, out_of=None, weak=False):
    """weak = the lid rule that only asks the input "cooled" and not whether its sensor is healthy."""
    o = (out_of or outputs)(after, i)
    out = []
    if o["heater"] and not (i["level_ok"] and i["lid_closed"] and i["sensor_ok"] and not i["too_hot"]):
        out.append("heater on without its conditions")
    if o["lid_free"] and not (i["cooled"] and (weak or i["sensor_ok"])):
        out.append("lid free without a healthy sensor that reads cold")
    if o["heater"] and o["vent"]:
        out.append("heater and vent together")
    return out


def examine(step, out_of=None, weak=False):
    bad, total = [], 0
    for state in STATES:
        for bits in itertools.product((False, True), repeat=len(INPUTS)):
            i = dict(zip(INPUTS, bits))
            total += 1
            for rule in broken_rules(step(state, i), i, out_of, weak):
                bad.append((state, rule))
    return total, bad


def normal_cycle(step):
    """The one path an operator sees in a normal run; returns the states and broken rules."""
    base = dict.fromkeys(INPUTS, False) | {"level_ok": True, "lid_closed": True, "sensor_ok": True, "cooled": True}
    path = [{"start": True}, {"cooled": False}, {"cooled": False, "hot_enough": True},
            {"cooled": False, "hot_enough": True, "time_done": True}, {"cooled": False}, {}, {}]
    state, seen, bad = "ready", ["ready"], []
    for change in path:
        i = base | change
        state = step(state, i)
        bad += broken_rules(state, i)
        if state != seen[-1]:
            seen.append(state)
    return seen, bad


def dead_share(rate, interval):
    """Mean share of time a hidden failure has disabled the protection."""
    x = rate * interval
    return 1 - (1 - math.exp(-x)) / x


def simulated_dead_share(rate, interval, years=400_000, seed=3):
    rng, dead, n = random.Random(seed), 0.0, int(years / interval)
    for _ in range(n):
        dead += max(0.0, interval - rng.expovariate(rate))
    return dead / (n * interval)


def alarms(limit, mean, sigma, back, wait=1, n=3600, seed=5):
    """Count alarms in n one-second samples. back = dead band; wait = samples in a row."""
    rng, on, row, count = random.Random(seed), False, 0, 0
    for _ in range(n):
        x = rng.gauss(mean, sigma)
        row = row + 1 if x > limit else 0
        if not on and row >= wait:
            on, count = True, count + 1
        elif on and x < limit - back:
            on = False
    return count


def main() -> None:
    n, bad = examine(next_state)
    m, worse = examine(faulty_next)
    write_output(__file__, "h_states", [
        f"states {len(STATES)}, inputs {len(INPUTS)}: 2^{len(INPUTS)} = {2 ** len(INPUTS)} per state, {n} cases",
        f"right program: {len(bad)} broken rules",
        f"program that trusts a failed sensor: weak lid rule finds"
        f" {len(examine(trusting_next, trusting_outputs, True)[1])},",
        f"  strong lid rule finds {len(examine(trusting_next, trusting_outputs)[1])} broken cases",
        f"condition forgotten: {len(worse)} broken rules in {m} cases, states {sorted({s for s, _ in worse})}",
        f"normal cycle, forgotten condition: {' > '.join(normal_cycle(faulty_next)[0])},",
        f"  broken rules seen: {len(normal_cycle(faulty_next)[1])}",
        f"force on a lid of 0.10 m2 at 10 kPa gauge: {10e3 * .10:.0f} N; at 203 kPa: {202.9e3 * .1:.0f} N",
    ])
    demand, hidden, shared = 0.10, 0.02, 0.05
    d1 = dead_share(hidden, 1)
    write_output(__file__, "i_protection", [
        f"dead share, 0.02 per year, test each year: {d1:.5f}",
        f"  half of rate x interval {hidden / 2:.4f}; simulated {simulated_dead_share(hidden, 1):.5f}",
        f"test every 5 years: {dead_share(hidden, 5):.4f} (approx {hidden * 5 / 2:.3f});"
        f" each month {dead_share(hidden, 1 / 12):.5f}",
        f"separate: {demand} x {d1:.4f} = {demand * d1:.2e} per year, once in {1 / demand / d1:.0f} years",
        f"shared sensor adds {shared} per year: total {demand * d1 + shared:.4f},"
        f" once in {1 / (demand * d1 + shared):.0f} years",
        f"  ratio {(demand * d1 + shared) / (demand * d1):.0f}",
        f"two thermometers, 2u 0.47 and 0.50: 2u of the difference {math.hypot(.47, .50):.2f} C",
        f"difference limit 1.0 C is {1.0 / (math.hypot(.47, .50) / 2):.1f} standard uncertainties",
    ])
    p = 0.5 * math.erfc(0.5 / math.sqrt(2))
    write_output(__file__, "j_alarms", [
        f"limit 0.05 C above the mean, noise 0.10 C: p = {p:.4f}, p(1-p) = {p * (1 - p):.4f},",
        f"  expected in one hour {3600 * p * (1 - p):.0f}",
        f"counted: no dead band {alarms(137, 136.95, .1, 0)}, dead band 0.5 C {alarms(137, 136.95, .1, .5)},"
        f" five in a row {alarms(137, 136.95, .1, 0, 5)}",
        f"  five in a row and dead band {alarms(137, 136.95, .1, .5, 5)}",
        f"clock 40 s apart on a ramp of 0.0828 C/s: {0.0828 * 40:.1f} C",
        f"excursion of 20 s, record each 60 s: seen with probability {20 / 60:.2f}",
        f"one record each second, 8 channels, 8 bytes + 8 bytes time: {86400 * 16 * 8 / 1e6:.1f} MB per day",
    ])


if __name__ == "__main__":
    main()
