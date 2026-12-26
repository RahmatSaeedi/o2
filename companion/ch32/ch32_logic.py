"""Chapter 32: the cause-and-effect matrix of the whole plant as a program, and four ways to test it.

    python companion/ch32/ch32_logic.py

Every signal is written so that 1 = "good and confirmed"; a lost signal reads 0.
"""
from __future__ import annotations

import math
import os
import random
import sys
import textwrap

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402

SIGNALS = ("net", "reset", "p_start", "interval", "no_open_permit", "level_valid", "not_dry", "spare_water", "shift_water",
           "feed", "train_in_production", "first_pass_quality", "second_pass_quality", "chlorine", "circulate", "released",
           "spare_unit")
# [start: matrix]
MATRIX = {                                   # output: signals that must ALL be good
    "start_permit": {"net", "reset", "p_start", "interval", "no_open_permit"},
    "washers": {"net", "reset", "level_valid", "not_dry", "spare_water"},
    "second_pass": {"not_dry"},             # no "reset": it moves the water of the loop (chapter 31)
    "stations": {"reset", "chlorine", "second_pass_quality", "circulate", "released"},
    "shift_ok": {"net", "level_valid", "shift_water"},
    "to_tank": {"reset", "feed", "train_in_production", "first_pass_quality"},
    "maintenance": {"net", "spare_unit"},
}


def outputs(s, matrix=MATRIX):
    """s: {signal: array of True/False, one place per test case}."""
    yes = np.ones_like(s["net"])
    return {o: np.logical_and.reduce([yes] + [s[c] for c in need]) for o, need in matrix.items()}
# [end: matrix]


# The order "hold the pulses" is not here: it is an order, sent only on a VALID pressure below 520 kPa. A lost signal gives no order.
# Rules written from the hazards, not from the matrix. Each is True where it is BROKEN.
RULES = {
    "disinfectant can reach a station": lambda o, s: o["stations"] & ~(s["circulate"] & s["released"]),
    "bad water can reach a station": lambda o, s: o["stations"] & ~(s["second_pass_quality"] & s["chlorine"]),
    "a pump runs on an empty tank": lambda o, s: (o["second_pass"] | o["washers"]) & ~s["not_dry"],
    "bad permeate enters the tank": lambda o, s: o["to_tank"] & ~s["first_pass_quality"],
    "cleaning chemical enters the tank": lambda o, s: o["to_tank"] & ~s["train_in_production"],
    "a train runs without treated feed": lambda o, s: o["to_tank"] & ~s["feed"],
    "a cycle starts on too little steam": lambda o, s: o["start_permit"] & ~(s["p_start"] & s["interval"] & s["no_open_permit"]),
    "something restarts by itself": lambda o, s: (o["start_permit"] | o["to_tank"] | o["washers"] | o["stations"]) & ~s["reset"],
    "washers use committed water": lambda o, s: o["washers"] & ~s["spare_water"],
    "a shift is promised without its water": lambda o, s: o["shift_ok"] & ~s["shift_water"],
    "the last spare unit is taken out": lambda o, s: o["maintenance"] & ~s["spare_unit"],
}
LATER = {                                    # added after the first list let mutants through
    "a permit rests on a lost signal": lambda o, s: ((o["washers"] | o["shift_ok"]) & ~(s["net"] & s["level_valid"]))
                                                    | ((o["start_permit"] | o["maintenance"]) & ~s["net"]),
}
SERVICE = {
    "all signals good but something is off": lambda o, s: np.logical_and.reduce(list(s.values()))
                                                          & ~np.logical_and.reduce(list(o.values())),
}
WATER = ("washers", "second_pass", "stations", "shift_ok", "to_tank")
STEAM = ("p_start", "interval", "no_open_permit")
INDEPENDENT = [(o, s) for o in WATER for s in STEAM] + [
    ("stations", "net"), ("stations", "first_pass_quality"), ("stations", "train_in_production"), ("second_pass", "net"),
    ("second_pass", "reset"),    ("start_permit", "spare_water"), ("start_permit", "released")]


def table(rows):
    """List of rows of 0/1 -> {signal: column}."""
    a = np.array(rows, dtype=bool)
    return {name: a[:, i] for i, name in enumerate(SIGNALS)}


def count(cases):
    return len(cases[SIGNALS[0]])


def cases_all():
    n = np.arange(2 ** len(SIGNALS))
    return {name: (n >> i) & 1 == 1 for i, name in enumerate(SIGNALS)}


def cases_normal():
    return table([[1] * len(SIGNALS)])


def cases_single():
    n = len(SIGNALS)
    return table([[1] * n] + [[int(i != j) for i in range(n)] for j in range(n)])


def cases_pairs(seed=1):
    """Greedy set in which every pair of signals takes all four pairs of values (2-way covering)."""
    rng, n = random.Random(seed), len(SIGNALS)
    left = {(i, j, a, b) for i in range(n) for j in range(i + 1, n) for a in (0, 1) for b in (0, 1)}
    out = []
    while left:
        best = max(([rng.randint(0, 1) for _ in range(n)] for _ in range(100)),
                   key=lambda v: sum(v[i] == a and v[j] == b for i, j, a, b in left))
        left -= {(i, j, best[i], best[j]) for i in range(n) for j in range(i + 1, n)}
        out.append(best)
    return table(out)


def broken(matrix, cases, rules):
    o = outputs(cases, matrix)
    return {k for k, r in rules.items() if r(o, cases).any()}


def caught(matrix, cases, rules):
    """True if one rule is broken in one case."""
    return bool(broken(matrix, cases, rules))


def coupled(matrix):
    """Signals that change an output they must not touch (one signal at a time, all else good)."""
    o = outputs(cases_single(), matrix)
    return [(name, s) for name, s in INDEPENDENT if not o[name][1 + SIGNALS.index(s)]]


def dropped():
    """Programs with one condition forgotten."""
    for o, need in MATRIX.items():
        for c in sorted(need):
            yield (o, c), {**MATRIX, o: need - {c}}


def added():
    """Programs with one condition too many."""
    for o, need in MATRIX.items():
        for c in SIGNALS:
            if c not in need:
                yield (o, c), {**MATRIX, o: need | {c}}


def main():
    allc, single = cases_all(), cases_single()
    sets = {"normal run": cases_normal(), "one bad signal": single, "all pairs": cases_pairs(), "all cases": allc}
    rules = {**RULES, **SERVICE}
    full = {**rules, **LATER}
    mutants = list(dropped())
    out = [f"signals {len(SIGNALS)}, outputs {len(MATRIX)}, conditions {sum(map(len, MATRIX.values()))}, "
           f"cases 2^{len(SIGNALS)} = {count(allc)}; rules {len(rules)} first, {len(full)} in all",
           f"the matrix itself breaks: {sorted(broken(MATRIX, allc, full)) or 'no rule'}; couplings {coupled(MATRIX)}",
           f"pairs of values {4 * math.comb(len(SIGNALS), 2)}, one test covers {math.comb(len(SIGNALS), 2)}", "",
           f"forgotten conditions: {len(mutants)} programs",
           "test set | tests | found, first rules | found, all rules"]
    for name, cs in sets.items():
        a = sum(caught(m, cs, rules) for _, m in mutants)
        b = sum(caught(m, cs, full) for _, m in mutants)
        out.append(f"{name:15s} | {count(cs):6d} | {a:3d} | {b:3d}")
    out += ["passed the first rules in all cases: " + ", ".join("/".join(k) for k, m in mutants if not caught(m, allc, rules))]
    thirty = [cases_pairs(seed) for seed in range(1, 31)]
    found = [sum(caught(m, cs, full) for _, m in mutants) for cs in thirty]
    out += [f"all pairs, 30 random sets: {min(map(count, thirty))} to {max(map(count, thirty))} tests, "
            f"found {min(found)} to {max(found)} of {len(mutants)}"]
    old = {**MATRIX, **{o: MATRIX[o] - {"reset"} for o in ("washers", "stations")}}
    weak = {**full, "something restarts by itself": lambda o, s: (o["start_permit"] | o["to_tank"]) & ~s["reset"]}
    out += [f"reset forgotten in two outputs: weak rule finds {sorted(broken(old, allc, weak)) or 'nothing'}, "
            f"full rule finds {sorted(broken(old, allc, full))}"]
    more = list(added())
    hit = [k for k, m in more if coupled(m)]
    out += ["", f"one condition too many: {len(more)} programs; a safety rule finds "
            f"{sum(caught(m, single, full) for _, m in more)}; the independence list finds {len(hit)}, not {len(more) - len(hit)}",
            f"independence list: {len(INDEPENDENT)} pairs"]
    nothing = {o: np.zeros(count(allc), bool) for o in MATRIX}
    out += ["", f"a program that permits nothing breaks: {sorted(k for k, r in full.items() if r(nothing, allc).any())}"]
    write_output(__file__, "logic", [w for s in out for w in (textwrap.wrap(s, 78) or [""])])


if __name__ == "__main__":
    main()
