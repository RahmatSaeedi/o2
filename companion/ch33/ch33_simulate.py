"""Second route: play the failures of the plant one after another on a long clock and count the hours.

It knows no binomial formula and no product rule. It keeps the assumptions: constant failure rates, exponential repairs.
"""
from __future__ import annotations

import heapq
import random

import ch33_model as M


def outages(rng, t_up, t_repair, horizon):
    """(start, end) of every repair of one unit."""
    out, t = [], rng.expovariate(1 / t_up)
    while t < horizon:
        e = t + rng.expovariate(1 / t_repair)
        out.append((t, e))
        t = e + rng.expovariate(1 / t_up)
    return out


def too_many(lists, allowed, horizon):
    """Intervals in which more than `allowed` of the units are down."""
    ev = sorted([(s, 1) for x in lists for s, _ in x] + [(e, -1) for x in lists for _, e in x])
    down, start, out = 0, None, []
    for t, step in ev:
        down += step
        if down > allowed and start is None:
            start = t
        elif down <= allowed and start is not None:
            out.append((start, min(t, horizon)))
            start = None
    return out


def group_outages(rng, name, horizon, n=None):
    m, total = M.counts(name)
    n = n or total
    tu, tr = M.d(name + "_mtbf"), M.d(name + "_mttr")
    if n == m:
        return too_many([outages(rng, tu, tr, horizon) for _ in range(n)], 0, horizon)
    g = M.d("common_cause_fraction")
    own = too_many([outages(rng, tu / (1 - g), tr, horizon) for _ in range(n)], n - m, horizon)
    return union([own, outages(rng, tu / g, tr, horizon)], horizon)


def union(lists, horizon):
    return too_many(lists, 0, horizon)


def total(x):
    return sum(e - s for s, e in x)


def pair_with_checks(rng, t_up, t_repair, t_check, horizon):
    """Two trains, one runs. The resting one fails unseen; it is found at the next changeover or when it is needed."""
    t, lost = 0.0, 0.0
    state = ["up", "up"]                    # up | hidden | repair
    run, check = 0, t_check
    inf = float("inf")
    while t < horizon:
        rate = [1 / t_up if s == "up" else 1 / t_repair if s == "repair" else 0.0 for s in state]
        step = rng.expovariate(sum(rate)) if sum(rate) else inf
        if t + step > check:
            if state.count("repair") == 2:
                lost += check - t
            t, check = check, check + t_check
            other = 1 - run
            if state[other] == "hidden":
                state[other] = "repair"
            elif state[other] == "up":
                run = other
            continue
        if state.count("repair") == 2:
            lost += step
        t += step
        i = 0 if rng.random() * sum(rate) < rate[0] else 1
        if state[i] == "repair":
            state[i] = "up"
            if state[run] != "up":
                run = i
        elif i == run:
            state[i] = "repair"
            other = 1 - i
            if state[other] == "hidden":
                state[other] = "repair"
            elif state[other] == "up":
                run = other
        else:
            state[i] = "hidden"
    return lost / t


def shared_shelf(rng, t_up, t_repair, share, lead, s, horizon, gamma, parts_common):
    """Two trains and ONE shelf with s parts, a new part ordered at once after each use. A common failure asks for one part
    (parts_common 1) or one for each train (2), each with the chance `share`. Returns the share of time with both down."""
    shelf = [0.0] * s                                                   # times at which the parts are there
    ev = [(rng.expovariate((1 - gamma) / t_up), i) for i in (0, 1)] + [(rng.expovariate(gamma / t_up), 2)]
    heapq.heapify(ev)
    down = [[], [], []]
    while ev[0][0] < horizon:
        t, i = heapq.heappop(ev)
        ready = t
        for _ in range(parts_common if i == 2 else 1):
            if rng.random() < share:
                heapq.heappush(shelf, t + lead)
                ready = max(ready, heapq.heappop(shelf))
        e = ready + rng.expovariate(1 / t_repair)
        down[i].append((t, e))
        heapq.heappush(ev, (e + rng.expovariate((gamma if i == 2 else 1 - gamma) / t_up), i))
    return total(union([too_many(down[:2], 1, horizon), down[2]], horizon)) / horizon


def tank_dry(stops, horizon):
    """Hours in which the tank is empty; the level is followed hour by hour from each stop until it is back to normal."""
    use, base, q = M.demand(), M.levels(), M.d("first_pass_permeate_flow")
    full = M.d("permeate_tank_volume") * M.d("tank_usable_fraction")
    dry, i = 0.0, 0
    while i < len(stops):
        t = stops[i][0]
        h = int(t)
        v = base[h % 24]
        while True:                                                     # one hour per pass
            while i < len(stops) and stops[i][1] <= h:
                i += 1
            off, k = 0.0, i
            while k < len(stops) and stops[k][0] < h + 1:
                off += max(0.0, min(stops[k][1], h + 1) - max(stops[k][0], h))
                k += 1
            need = use[h % 24]
            v += q * (1 - off) - need
            if v < 0:
                dry += min(-v / need, 1.0)
                v = 0.0
            v = min(v, full)
            h += 1
            if v >= base[h % 24] - 1e-6 and (i >= len(stops) or stops[i][0] >= h):
                break
        while i < len(stops) and stops[i][1] <= h:
            i += 1
    return dry
