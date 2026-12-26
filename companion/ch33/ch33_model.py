"""Chapter 33: availability of single units, groups with spares, chains, tank and standby.

Times in hours. u = unavailability of one unit, gamma = share of the failures that stop all equal units together.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read  # noqa: E402

YEAR = 8760.0


def d(key):
    return read("design", key)


def survival(t, t_up):
    """Chance that a unit with constant failure rate 1/t_up works for the time t without a failure."""
    return math.exp(-t / t_up)


def unavailability(t_up, t_repair):
    return t_repair / (t_up + t_repair)


def at_least(m, n, u):
    """Chance that fewer than m of n INDEPENDENT units work."""
    return sum(math.comb(n, j) * u ** j * (1 - u) ** (n - j) for j in range(n - m + 1, n + 1))


def group(m, n, u, gamma):
    """The same with the share gamma of the failures common to all units; a group without a spare has no such split."""
    if m == n:
        return at_least(m, n, u)
    return 1 - (1 - at_least(m, n, u * (1 - gamma))) * (1 - gamma * u)


def chain(qs):
    """Unavailability of a chain of independent stages that must all work."""
    a = 1.0
    for q in qs:
        a *= 1 - q
    return 1 - a


GROUPS = {"sterilizer": ("sterilizers_duty", "sterilizers_total"), "generator": ("generators_duty", None),
          "first_pass": (1, "first_pass_trains"), "second_pass": (1, "second_pass_units"), "pretreatment": (1, 1), "power": (1, 1)}
STERILE = ("sterilizer", "generator", "first_pass", "pretreatment", "power")
DIALYSIS = ("first_pass", "second_pass", "pretreatment", "power")
SHARED = ("first_pass", "pretreatment", "power")


def counts(name):
    m, n = GROUPS[name]
    if name == "generator":
        return d("generators_duty"), d("generators_duty") + d("generators_standby")
    return (d(m) if isinstance(m, str) else m), (d(n) if isinstance(n, str) else n)


def unit(name):
    return unavailability(d(name + "_mtbf"), d(name + "_mttr"))


def q_group(name):
    m, n = counts(name)
    return group(m, n, unit(name), d("common_cause_fraction"))


def both(own_a, own_b, shared):
    """Chance that two services are out together: a shared stage fails, or both own parts fail."""
    s = chain(shared)
    return s + (1 - s) * chain(own_a) * chain(own_b)


def standby(t_up, t_repair, t_check):
    """Pair of equal units, one runs; the resting one may have failed unseen until the next check. Small rates only."""
    return t_repair * (t_repair + t_check / 4) / t_up ** 2


def uncovered(t_repair, cover):
    """Mean length of the part of an exponential repair that is longer than `cover`."""
    return t_repair * math.exp(-cover / t_repair)


def poisson(j, a):
    return math.exp(-a) * a ** j / math.factorial(j)


def waiting(s, a):
    """Mean number of failures that wait for a part: s parts owned, on average a parts under way (Poisson)."""
    return a - s + sum((s - j) * poisson(j, a) for j in range(s))


def repair_time(s, t_ready, share, lead, a):
    """Mean repair time with s parts; mean wait = waiting failures x delivery time / parts asked for in one delivery time."""
    return t_ready + share * lead * waiting(s, a) / a


# ---- permeate tank --------------------------------------------------------
def demand(shed_rinse=False):
    if not shed_rinse:
        return d("permeate_hourly_demand")
    back = d("second_pass_permeate_flow") * (1 / d("second_pass_recovery") - 1)
    return [(x + back * r) * (1 + d("permeate_loss_fraction")) for x, r in
            zip(d("dialysis_hourly_profile"), d("second_pass_run_profile"))]


def levels(volume=None):
    """Usable water at the START of each hour with one train running."""
    v = (volume or d("permeate_tank_volume")) * d("tank_usable_fraction")
    gone = d("tank_deficit_profile")
    return [v - gone[(h - 1) % 24] for h in range(24)]


def cover(volume=None, shed_rinse=False):
    """Hours until the tank is empty if production stops at the start of each hour 0..23."""
    use, out = demand(shed_rinse), []
    for h, v in enumerate(levels(volume)):
        t, k = 0.0, h
        while v > use[k % 24]:
            v -= use[k % 24]
            t, k = t + 1, k + 1
        out.append(t + v / use[k % 24])
    return out


def pass_fraction(t_repair, hours):
    """Share of the outage hours upstream that reaches the users, failures spread evenly over the day."""
    return sum(math.exp(-x / t_repair) for x in hours) / len(hours)


def pass_in_window(t_repair, hours, start=6, stop=21, step=0.05):
    """Share of the dry-tank hours that fall between the clock hours start and stop."""
    inside = total = 0.0
    for h, x in enumerate(hours):
        for k in range(int(12 * t_repair / step)):
            t = x + (k + .5) * step
            p = math.exp(-t / t_repair)
            total += p
            inside += p * (start <= (h + t) % 24 < stop)
    return inside / total


def dialysis_hours(par, hours=None, trains=2, lines=1, units2=2, credit=True):
    """Hours a year without dialysis water, by cause. par: (t_up, t_repair) of each group and gamma."""
    g = par["gamma"]
    h = hours or cover()
    f = (lambda tr: pass_fraction(tr, h)) if credit else (lambda tr: 1.0)

    def pair(name, n):
        tu, tr = par[name]
        u = unavailability(tu, tr)
        if n == 1:
            return 0.0, u, tr
        return at_least(1, n, u * (1 - g)), g * u, tr

    own, com, tr = pair("first_pass", trains)
    first = own * f(tr / trains) + com * f(tr)
    own, com, tr = pair("pretreatment", lines)
    pre = own * f(tr / lines) + com * f(tr)
    own, com, tr = pair("second_pass", units2)
    return {"pretreatment": pre * YEAR, "first_pass": first * YEAR, "second_pass": (own + com) * YEAR,
            "power": unavailability(*par["power"]) * YEAR}


def project():
    p = {k: (d(k + "_mtbf"), d(k + "_mttr")) for k in ("first_pass", "second_pass", "pretreatment", "power")}
    p["gamma"] = d("common_cause_fraction")
    return p


def options(par, hours, big, slow=None):
    """Hours a year without dialysis water after each purchase, one at a time."""
    tot = lambda **k: sum(dialysis_hours(k.pop("par", par), **k).values())          # noqa: E731
    tu, tr = par["pretreatment"]
    return {"base": tot(hours=hours), "third_train": tot(hours=hours, trains=3), "third_second_pass": tot(hours=hours, units2=3),
            "tank": tot(hours=big), "repair": tot(par=dict(par, pretreatment=(tu, tr / 2)), hours=hours),
            "second_line": tot(hours=hours, lines=2)}
