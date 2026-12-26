"""Chapter 29: operating sequence of one reverse-osmosis train, and the test of all its cases."""
from __future__ import annotations

import itertools

STATES = ("stop", "fill", "ramp", "rinse", "produce", "flush", "fault", "clean")
INPUTS = ("run", "pretreat_ok", "suction_ok", "pressure_ok", "drain_flow_ok", "temp_ok", "quality_ok",
          "time_done", "clean_key", "spool_in", "reset", "released")
WATER = ("fill", "ramp", "rinse", "produce", "flush")


# [start: states]
def next_state(state, uncleared, i):
    """One scan. Returns the new state and the memory `uncleared`:
    cleaning chemical was used and its removal is not yet proven."""
    released = state == "rinse" and i["time_done"] and i["released"]
    uncleared = state == "clean" or (uncleared and not released)
    connected = i["spool_in"] or i["clean_key"]
    healthy = (i["pretreat_ok"] and i["suction_ok"] and i["pressure_ok"]
               and i["temp_ok"] and not connected)

    def go():
        if state == "fault":
            return "flush" if i["reset"] and healthy else "fault"
        if state == "flush":
            return "fault" if connected else "stop" if i["time_done"] else "flush"
        if state == "clean":
            return "clean" if connected else "flush"
        if state == "stop":
            if i["clean_key"] and i["spool_in"]:
                return "clean"
            return "fill" if i["run"] and healthy else "stop"
        # fill, ramp, rinse, produce
        if not healthy or (state in ("rinse", "produce") and not i["drain_flow_ok"]):
            return "fault"
        if not i["run"]:
            return "flush"
        if state == "produce":
            return "produce" if i["quality_ok"] and not uncleared else "rinse"
        if not i["time_done"]:
            return state
        if state == "rinse":
            return "produce" if i["quality_ok"] and not uncleared else "rinse"
        return {"fill": "ramp", "ramp": "rinse"}[state]
    return go(), uncleared
# [end: states]


def outputs(state):
    """Permeate has one open way in every state: tank, drain, or back to the cleaning tank."""
    return dict(pump=state in ("ramp", "rinse", "produce"),
                inlet=state in ("fill", "ramp", "rinse", "produce"),
                flush_water=state == "flush",
                drain={"fill": "wide", "flush": "wide", "ramp": "control", "rinse": "control", "produce": "control",
                       "clean": "closed"}.get(state, "small"),
                permeate={"produce": "tank", "clean": "cleaning tank"}.get(state, "drain"))


RULES = ("1 pump only with suction and below the pressure and temperature limits",
         "2 no untreated water at the membrane",
         "3 permeate to the tank only with proven quality and a running pump",
         "4 no water from the train while key or spool piece is in place",
         "5 no running on with too little drain flow",
         "6 out of a trip only by reset and with the cause gone",
         "7 after chemical cleaning, to the tank only after the signed release",
         "8 cleaning solution neither to the permeate tank nor to the drain")


def broken_rules(old, uncleared, new, i):
    """Rules on one scan: state before, memory before, state after, inputs of the same scan."""
    o, connected = outputs(new), i["spool_in"] or i["clean_key"]
    safe = i["suction_ok"] and i["pressure_ok"] and i["temp_ok"]
    bad = (o["pump"] and not safe,
           o["inlet"] and not i["pretreat_ok"],
           o["permeate"] == "tank" and not (i["quality_ok"] and o["pump"]),
           new in WATER and connected,
           old in ("rinse", "produce") and o["pump"] and not i["drain_flow_ok"],
           old == "fault" and new != "fault" and not (i["reset"] and safe and i["pretreat_ok"] and not connected),
           o["permeate"] == "tank" and uncleared and not i["released"],
           new == "clean" and (o["permeate"] != "cleaning tank" or o["drain"] != "closed"))
    return [rule for rule, b in zip(RULES, bad) if b]


def forget(name, value=True, only=None):
    """The same program, blind for one input: it always reads `value` (in the state `only`, or in all)."""
    def step(state, uncleared, i):
        return next_state(state, uncleared, dict(i, **{name: value}) if only in (None, state) else i)
    return step


forgetful = forget("quality_ok", only="rinse")
# rule number -> program with the fault that this rule must find
SEEDED = {1: forget("suction_ok"), 2: forget("pretreat_ok"), 3: forgetful, 4: forget("spool_in", False),
          5: forget("drain_flow_ok"), 6: forget("reset"), 7: forget("released")}


def examine(step):
    bad, total = [], 0
    for state, uncleared in itertools.product(STATES, (False, True)):
        for bits in itertools.product((False, True), repeat=len(INPUTS)):
            i = dict(zip(INPUTS, bits))
            total += 1
            new, _ = step(state, uncleared, i)
            bad += [(state, rule) for rule in broken_rules(state, uncleared, new, i)]
    return total, bad


GOOD = dict.fromkeys(INPUTS, False) | dict(pretreat_ok=True, suction_ok=True, pressure_ok=True,
                                          drain_flow_ok=True, temp_ok=True, quality_ok=True)


def follow(changes, step=next_state, state="stop", uncleared=False):
    """States reached for a list of input changes; every change is held for one scan."""
    seen, bad = [state], []
    for change in changes:
        i = GOOD | change
        old, before = state, uncleared
        state, uncleared = step(old, before, i)
        bad += broken_rules(old, before, state, i)
        seen.append(state)
    return seen, bad


RUN, DONE = dict(run=True), dict(run=True, time_done=True)
START = [RUN, DONE, DONE, DONE]                                  # stop > fill > ramp > rinse > produce


def normal_day(step=next_state):
    """The path of a day without a fault."""
    seen, bad = follow([*START, RUN, {}, dict(time_done=True)], step)
    return [s for k, s in enumerate(seen) if k == 0 or s != seen[k - 1]], bad
